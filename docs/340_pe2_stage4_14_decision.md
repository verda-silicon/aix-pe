# 340. PE-2 Stage 4.14: the owner's decision on the Stage 4.13 submission (record)

> Status: **DECISION RECORD** (owner; on docs/339 at `72927b1`). Branch `pe2/stage4.14` from `e491cdc`. **Stage 4 remains NOT ACCEPTED.** E3, Stage 5, synthesis, remote CI and changes to sibling repositories remain unauthorized.

## 1. S413-1 accepted

**Recorded:**
- U-1 is established within the reviewed yosys revision and flow; **U-2 is NOT MET**;
- no comparator change, re-analysis, elaboration or solver run occurred;
- KL-1 and KL-2 remain NOT ESTABLISHED;
- the authorized retained-control re-analysis stays unused and is **superseded** by the new construction.

**Preserved:** every historical failure, timeout, hash and diagnostic classification.

**Not generalized:** the negative gate does not mean that every structural approach is impossible.

## 2. S413-2: A1 released for KL-1 and KL-2, behind a soundness gate

**The change:** correspondence on each boundary model's **final pre-SMT netlist** replaces the engine-alone transfer.

**Before execution, these premises are established and documented:**
1. the final JSON and the SMT model come from the same elaborated design;
2. no intervening transformation changes the compared semantics;
3. the SMT writer's internal transformations are absent or accounted for, failing closed on unsupported cells;
4. literal x and z are handled by the exact final-model semantics, with their provenance kept distinct;
5. unconstrained signals, uninitialized state, undriven wires and nondeterministic cells are never correlated;
6. cross-copy optimization, register merging and aliases preserve the original arbitrary-equal-state obligation, shown against the original state and assertion inventory, not by surviving names alone;
7. every next-state function, compared output, boundary signal and cut position is accounted for;
8. the cut introduces no circular proof and silently assumes no equality of acceptance, next state or outputs.

**If any premise fails:** stop before the campaign.

**Per-model statements stay separate:**

| model | statement |
|---|---|
| KL-1 | E2 against the intermediate, under NA-K |
| KL-2 | the intermediate against its masked-start counterpart, without the shape assumption |

The output exclusions and the proof scope are kept. Neither result is to be called engine equivalence.

## 3. Controls and preregistration

- **The elaborated two-copy C-S control** replaces the unused re-analysis.
- **Host-only unit controls,** through the actual comparator entry points: undefined constants, nondeterministic leaves, nested muxes, register aliases, merged registers, cut ordering, start leakage, unsupported cones.
- **Expected mutation effects** are specified after final-model optimization. The discrimination of C-S, C-B1 and C-B2 is kept.
- **An explicit final-model-to-observer correspondence check** replaces the old structural-report register check.
- **Review:** non-author review **R-23**, including the unreviewed final R-22 corrections. Every blocking finding is resolved before the preregistration is committed.
- **A control** that shows an unexpected discrepancy, missing state, an unsupported construct or vacuity **fails**.

## 4. Allocations

| size | elaborations | solver | A1 plans |
|---|---:|---:|---:|
| 4x4 | 5 remaining | 180 s | 5 |
| 16x16 | 6 | 240 s | 2 |
| 64x64 | 6 | 480 s | 2 |

- Per-check limits are unchanged, and the margin is no retry allowance.
- **Order:** C-S at 4x4; the remaining 4x4 controls and positive checks; 16x16 after the complete 4x4 gate; 64x64 after the complete 16x16 gate.
- **Retained:** netlists, models, scripts, inventories, cut mappings, logs and hashes.
- **Counting:** one two-copy model elaboration is one; failed ones count.
- No repeated elaboration, retry, full-engine miter or limit increase.
- **A failed gate, control or acceptance check stops the A1 lane.**

## 5. S413-3: Route C (direct reproof), 4x4, ≤ 4 elaborations, ≤ 140 s

**What is re-proved:** the lifecycle list and `S42_DR` on the intermediate, under:
- live writes, with L-1a;
- no NA-K;
- the original reset environment;
- the grant cut where required;
- the original base, step, cover and negative-control obligations.

**Conditions:**
- the properties and assumptions must correspond exactly to KL-4's consumed premises;
- an independent unit with its own preregistration and review, needing no A1 result;
- **it establishes neither KL-1, KL-2, S, T nor M-11.**

Route B is not released.

## 6. Release gates

- **KL-3:** only after KL-1 and KL-2 at all three sizes; 430 s / 13 elaborations; R-19 and a committed preregistration.
- **KL-4: NOT RELEASED** (820 s / 28 elaborations reserved). Route C does not authorize it.
- **Unchanged:** the RF-2 theorem, the M-11 criterion and the shared-resource assumptions.

## 7. S413-5: historical structural-evidence audit (documentation only)

**Scope:** docs/153, docs/241, and every accepted transfer of structural identity between separately elaborated or optimized models.

**Per item, recorded:**
- the revisions;
- the pipelines;
- literal or implicit x in the cones;
- the premise the transfer depends on;
- the downstream reliance.

**Classes:** UNAFFECTED (with a demonstrated reason), CONDITIONAL (with the exact premise), AT RISK, NOT ASSESSED.

**Rules:**
- unrelated solver results are not invalidated merely for using yosys;
- an affected transfer is not kept merely because it was accepted;
- no run of any kind;
- **an affected dependency of A1 or Route C stops that unit.**

## 8. S413-4 and obligations

- docs/324 stays the controlling handoff; no contract change.
- **Retained obligations:**
  - M-5 and M-11 (mandatory);
  - M-2;
  - cell-level M-4;
  - D-3 I-2;
  - M8-T/L/A (to E3);
  - XK-0 at the larger sizes;
  - NA-K, IO-K, L-1a, L-1b and OB-8;
  - the open Architecture handoffs.

## 9. Submission

- A1, Route C and the audit are submitted as **separately dispositioned** units.
- The matrices, the dependency graph and the ledgers are updated.
- E2 and the intermediate are unchanged.
- The submission reports the actual consumption, failures, unsupported premises and review limitations.
- Pushed with `[skip ci]`; no merge.
