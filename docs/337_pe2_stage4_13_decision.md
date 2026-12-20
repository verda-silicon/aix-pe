# 337. PE-2 Stage 4.13: the owner's decision on the Stage 4.12 submission (record)

> Status: **DECISION RECORD** (owner; on docs/336 at `9ff580b`). Branch `pe2/stage4.13` from `e711483` (the Stage 4.12 record test on top of `9ff580b`). **Stage 4 remains NOT ACCEPTED. Stage 5 is not authorized.**

## 1. S412-1: the execution record is accepted

- **Accepted:**
  - the corrected loader, within its demonstrated retained-netlist scope;
  - `s412_csr_4x4k4` as an INFRA_FAILURE caused by the preregistered undefined-bit comparison rule.
- **Preserved:**
  - the Stage 4.11 loader failure and the Stage 4.12 comparator failure;
  - every Stage 4.10 timeout;
  - every retained artifact hash;
  - the diagnostic recomputation, classified as **diagnosis, not acceptance evidence**.
- **Not established:** the detection of the injected mutations inside the failed control does **not** establish C-S. No new KL-1 or KL-2 result was established.

## 2. S412-2: S412-R2 is authorized conditionally, behind a soundness gate

**U-1, the actual undefined-bit semantics.** Before the comparator acceptance rule changes, inspect the exact yosys version, its source, the transformation pipeline and the available retained solver models. Record:
- the yosys revision and the executable's provenance;
- how the SMT back end represents literal x bits;
- whether each occurrence gets a fixed or an independent symbolic value;
- whether earlier passes exploit or eliminate undefined values;
- whether the structural and the boundary models have compatible semantics;
- the treatment of z bits.

Source-text review and inspection of existing artifacts are authorized. **No new yosys toy elaboration, SMT model generation or solver experiment.** The semantics may not be inferred from the diagnostic recomputation.

**U-2, the comparator correction (conservative):**
- A shared deterministic representation of literal x is allowed **only if U-1 shows it sound** for the actual proof-model semantics.
- Independently unconstrained values are not correlated, and z is not equated with x automatically.
- Undriven signals, nondeterministic inputs, `$anyseq`, `$anyconst` and unsupported cells keep their fail-closed rules.
- A reviewed argument is required that structural equivalence under the revised representation establishes theorem S for the applicable solver model.
- **If this premise cannot be established: stop and submit alternatives.** No silent `setundef -zero`, no solver-model change, no proof-contract change.

**U-3, unit validation before the re-analysis.** Host-side fixtures, with no elaboration and no solver:
- x in identical and in different positions, x against a defined constant, z;
- literal x against unconstrained signals;
- nested `$mux` / `$pmux` cones;
- the mutation-discrimination requirements.

The tests follow the established semantic rule, not a desired verdict. Non-author review **R-22**, then the preregistration is committed before any acceptance check.

## 3. Retained control

- The hashes are verified against docs/329 and docs/334.
- **One** fresh re-analysis is allowed under a new identifier, with no elaboration.
- It must detect **exactly** the prescribed injected changes, with no unexplained mismatch or unsupported free cone. Every original criterion is kept.
- **If it fails again, this recovery unit stops.**

## 4. Remaining structural verification

Only after the control meets its complete criteria. Within the same ceilings:

| size | elaborations | solver |
|---|---:|---:|
| 4x4 | 5 | 180 s |
| 16x16 | 6 | 240 s |
| 64x64 | 6 | 480 s |

- The docs/328 limits and order are kept, and the earlier failed elaboration stays counted. Each size is released only after the smaller sizes meet their criteria.
- No new allocation, full-engine miter, limit increase or retry.

## 5. S412-3: Route A and the fallbacks are kept

- **Kept:** theorem T, O-1 to O-7, and the exclusive fallback table (B: ≤ 4 elaborations / 100 s; C: ≤ 4 / 140 s).
- **Order:** Route A is evaluated only after the positive structural and boundary results exist. A missing or failed theorem S does not select B or C.
- **Recorded explicitly:** the effect of the revised undefined-bit semantics on T.
- **Scope:** T-0 and T-4 keep their scopes. The text part of T-3 is no substitute for netlist evidence.

## 6. Release boundaries

- **KL-3:** only after KL-1 and KL-2 at all three sizes, with R-19 and a committed preregistration; 430 s / 13 elaborations.
- **KL-4:** unreleased; its 820 s / 28 elaborations stay reserved. An established premise transfer is not a KL-4 result.

## 7. S412-4

docs/324 remains the controlling handoff. No architecture decision is needed for this recovery. E2 and the intermediate are unchanged.

## 8. Submission

- The dependency graph, the applicability matrix and the mandatory criteria are updated.
- Every unresolved obligation is retained: M-5, M-11, M-2, cell-level M-4, D-3 I-2, M8-T/L/A, XK-0 at the larger sizes, and the upstream assumptions and handoffs.
- The actual ledger is recorded.
- Pushed with `[skip ci]`; no merge, remote CI, E3, Stage 4 acceptance or Stage 5.
