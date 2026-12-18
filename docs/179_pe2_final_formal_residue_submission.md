# 179. PE-2 final formal residue: submission

> Status: SUBMISSION for the owner's review (docs/175). **Stopped here.** Stage 2 remains conditionally accepted, not PASS. Architecture A remains normative; W48 the production default; B56/S24 the preferred implementation-direction candidate; B64/S32 a numerical reserve. Stage 3 is not started. Nothing in `aix-arch` was modified (read-only); the tag `pe1_5-conditional-closure` is unchanged; no functional RTL, no simulation, no synthesis, no numerical experiment. **The decision text was received truncated inside item 8 ("Submit:" and the first words of the first entry); this submission covers every item of the decision and assumes the usual stop condition (docs/175 status note).**

## 1. What is submitted

| item of docs/175 | document | result in one line |
|---|---|---|
| 1 candidate-parameter evidence | docs/176 section 1 | every proof record listed with the configuration it was run at; default-parameter records (Stage 1, Stage 2 engine checks, docs/163) are not relabelled; candidate-parameter records are docs/171 and the `c*` checks of docs/176 |
| 2 Stage 1 formal obligation | docs/176 sections 2, 8.1, 8.2 | correspondence of the original harness with the restated assertions ESTABLISHED (machine-checked parts, composed) at the original configuration and at the candidate parameters at four sizes; **closure PROPOSED**, not declared |
| 3 reduced-size compositional equivalence | docs/101 section 13 | recorded: CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4 AND 16x16 UNDER STATED ASSUMPTIONS; 64x64 NOT ESTABLISHED as a disposition |
| 4 final formal activity | docs/176 | 193 checks, 1,053.8 of 3,600 solver-seconds, longest 19.0 s, no timeout; **64 x 64 job-length invariant ESTABLISHED by per-row decomposition** |
| 5 IO-K | docs/177 | requirement text IOK-1 to IOK-9 for the next contract amendment; not applied to the contract; implementation and verification OPEN |
| 6 AE-14 | docs/178 | disposition recorded; reconciliation: **not closed in the original wording**; residuals AE-14-R1 to R6 kept separately |
| 7 other dispositions | docs/101 section 13; section 6 below | T-1, AC-76 open; no study started; W64/S32 not implemented; handoff preserved; CI not triggered |

## 2. Stage 1 formal obligation: evidence references for the proposed closure

| step | checks | where |
|---|---|---|
| restated sixteen and twenty invariants, by induction on the control abstraction | default parameters: `s1inv_base_a1`, `s1inv_ind_a1`, `s1inv_ind_rst_a1`, `s1inv_cover`, `s1inv_canary`. Candidate parameters: `s1c_base_*`, `s1c_ind_*`, `s1c_ind_rst_*` at four sizes, `s1c_cover_4x4k4`, `s1c_canary_4x4k4` | `results/pe2_pd/ledger.jsonl` (docs/163); `results/pe2_fc/ledger.jsonl` (docs/171) |
| same engine, same environment, same assumptions; instrumentation outside the control | `env_*` (five configurations, two reset variants), `envneg_4x4k4`; `inst3_4x4k4` | `results/pe2_fr/ledger.jsonl`; docs/163 |
| same kind of check, same sampling | `samp_*` | `results/pe2_fr/ledger.jsonl` |
| guards equal; conditions equal; ghost equal | `eq_base_*`, `eq_ind_*`, `eq_cover_d4x4k4`, `eq_cover_c4x4k4`, `eq_canary_d4x4k4` | the same |
| the original sixteen from the restated set, first-cycle and free reset | `fwd_base_*`, `fwd_ind_*`, `fwd_base_rst_*`, `fwd_ind_rst_*`, `fwd_cover_d4x4k4`, `fwd_rst_cover_d4x4k4`, `fwd_canary_d4x4k4` | the same |
| abstraction to the concrete engine | default parameters: `refd_4x4k4`, `cellctl_*`. Candidate parameters: `ref_*` at four sizes, `cellctl_*` | `results/pe2_fr`, `results/pe2_pd`, `results/pe2_fc` |
| original non-vacuity (concrete engine) | `f2_cover`, `f3_canary`, `f5_reset_cover` | `results/pe2_s1/ledger.jsonl` (docs/136, 137) |
| preserved, unchanged | `f1_bmc`, `f4_reset_bmc`, `f6_induction`: TIMEOUT; `s1abs_bmc_d20`: TIMEOUT; `ghost_4x4k4`, `xc_4x4k4`: NOT ESTABLISHED; `jlc_ind_64x64k128`: TIMEOUT | their ledgers |

Proposed wording and its limits: docs/176 8.2. It is a compositional result under the Stage 1 environment assumptions, including the legal-shape assumption that is IO-K.

## 3. 64 x 64 job-length invariant

ESTABLISHED at the candidate parameters with free reset: partition check, G0 (132 assertions; 2.8 s), 64 row groups (192 assertions each; 11.4 to 19.0 s each), base cases for all; method validated at 4 x 4 with covers and canary (docs/176 8.3). No missing premise. Conditional on IO-K like every engine proof. The disposition "whole-engine equivalence at 64x64: NOT ESTABLISHED" is the owner's and is not changed by this submission; what changed is that premise P2 of the composition is no longer missing at 64 x 64.

## 4. Execution accounting

| | authorized | used |
|---|---|---|
| solver time | 3,600 s | **1,053.8 s** (179 solver checks) |
| longest individual check | 900 s limit | 19.0 s; no timeout |
| structural checks (no solver) | - | 14 (12 preregistered, 2 by amendment) |
| amendments | recorded before execution | FR-A1 (negative control of ENV), FR-A2 (control refinement at default parameters) |
| RTL simulation / synthesis / functional RTL changes | 0 / 0 / 0 | 0 / 0 / 0 |
| numerical experiments, R1 reruns, captures, downloads | 0 | 0 |
| unused solver budget | - | 2,546.2 s, not carried forward |

Commits of this activity, all `[skip ci]`: the decision record; the preregistration (before any check); FR-A1; the ledger of the preregistered checks; FR-A2; this submission.

## 5. Things the owner should know that are not results

- New verification code carries the correspondence: `formal/pe2_fr/sc_couple.sv` (observer) and `tools/pe2_fr.py` (which inserts one cell into the flattened RTLIL text and converts or removes property cells). Its text editing is unit-tested and every result has covers or a canary, but it has had no independent review.
- One coupling property was corrected by reasoning BEFORE the preregistration (recorded in its status note); nothing was changed after a solver ran.
- FR-A2 exists because the preregistration cited `abs3_4x4k4` for a refinement it does not show; the amendment says so.
- AE-14 is not closed although every executed comparison agrees: the reconciliation found two semantic cases of the reference that no configuration exercised.

## 6. CI: intended workflow and candidate revision (NOT triggered)

Status: **NO RESULT — ACCOUNT BILLING REFUSAL.** Nothing was triggered; every commit since the refusal carries `[skip ci]`.

| | |
|---|---|
| workflow | `.github/workflows/ci.yml` (name `ci`), started manually (`workflow_dispatch`) on branch `main`, input `target_scale` = false (the 64 x 64 baseline runs excluded) |
| candidate revision | the commit that carries this document's results; its hash is recorded in the line below by the following commit, which changes nothing else |
| what it would answer | AC-38 / AC-81 (no CI result since the refusal) for the repository state at that revision |
| condition | billing restoration confirmed AND explicit release by the owner of this revision and this workflow. Until then: not triggered |

Candidate revision: `e47d0d5` (branch `main`). The commit that records this line changes only this line.

## 7. Decisions requested

1. Stage 1 formal obligation: accept or reject the proposed closure (docs/176 8.2), or name what an independent review of the observer and the composition must cover first.
2. Whether the conditional compositional equivalence disposition is extended to 64 x 64 now that its job-length premise is established there, or stays NOT ESTABLISHED.
3. IO-K: the requirement text of docs/177 for the next contract amendment, and when that amendment is issued.
4. AE-14: whether the two unexercised semantic cases (AE-14-R1) and the 86 R1 configurations (AE-14-R2) are to be run, accepted by argument, or left open.
5. CI: billing, then release of the named workflow and revision.
6. Still open and untouched: T-1 and AC-76; AE-1 (Stage 5); AR-1 and the handoff obligations; OB-2 / OB-3 composition review; AC-70 amendment; OB-8.
