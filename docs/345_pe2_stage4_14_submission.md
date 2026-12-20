# 345. PE-2 Stage 4.14 submission

> Status: **SUBMISSION, stopped for review** (owner, docs/340).
> - **Branch:** `pe2/stage4.14` from `e491cdc`; not merged.
> - **Engines:** E2 `b1e0f11` and the intermediate unchanged.
> - **Not done:** E3, Stage 5, synthesis, remote CI, sibling-repository changes.
> - **Stage 4 is NOT ACCEPTED.**
> - **Records:** decision docs/340; A1 preregistration docs/341 (review R-23); Route C preregistration docs/342 (review R-24); audit docs/343 (review R-24); results docs/344.

## 0. The three units, dispositioned separately

| unit | outcome | consumption |
|---|---|---|
| **A1** (KL-1 / KL-2 on the final pre-SMT netlists) | **STOPPED at its first check.** The elaborated C-S control found both injected changes, but one optimiser width difference in one copy (`mx_stream_p.v:403`) made 433 more register groups and three outputs mismatch: INFRA. The soundness gate itself (P-1 to P-8) passed on the model. **KL-1, KL-2 NOT ESTABLISHED** | 0 s; 1 elaboration (S411-4: 2 of 6 used) |
| **Route C** (KL-4's premises, direct reproof, 4x4) | **ESTABLISHED as preregistered:** the lifecycle list and `S42_DR` on the intermediate, live writes, L-1a, no NA-K, the grant cut; base, step, 6 of 6 covers, both negative controls | 22.2 of 140 s; 4 of 4 elaborations |
| **Historical audit** (docs/343) | **Every function-identity transfer CONDITIONAL on definedness; support-only items UNAFFECTED.**<br>• **AT RISK** accepted conclusions: S1-F, the TW = 10 equivalence, W48 / W56 control equivalence, the A-8 concrete-engine closure, M-12, the M-11 ctl / arr components.<br>• **No premise** of A1 or Route C | none |

## 1. Ledger

| allocation | check | class | solver s | elaborations |
|---|---|---|---|---|
| S411-4 | `s414_cs_4x4k4` | INFRA_FAILURE | 0.0 | 1 |
| | six further 4x4 A1 checks | NOT_RUN | 0 | 0 |
| S414-C | `s414c_drc_base_4x4k4` | PASS | 15.8 | 1 (`c:drc`) |
| | `s414c_drc_ind_4x4k4` | PASS | 2.2 | (same model) |
| | `s414c_drc_cover_4x4k4` | PASS (6 / 6) | 3.3 | 1 |
| | `s414c_drc_canary_4x4k4` | EXPECTED_NEGATIVE | 0.5 | 1 |
| | `s414c_lw_canary_4x4k4` | EXPECTED_NEGATIVE | 0.4 | 1 |

**Cumulative Stage 4 solver time:** 4,948.6 of 10,393 s.

**Preserved:** every earlier failure, timeout, hash and diagnostic classification: `s411_cs`, `s412_csr`, the Stage 4.10 TIMEOUTs, docs/329 / 334 / 338.

## 2. Proof-dependency graph (after Stage 4.14)

```
A1: P-1..P-8 gate (passed on a1:cs) -> C-S (INFRA: width normalisation) -X-> S1 / B1 -> KL-1 ; S2 / B2 -> KL-2   [NOT ESTABLISHED]
                                                                      -> KL-3 (not released)
Route C (established, 4x4): list + S42_DR on the intermediate, live writes, no NA-K, g cut
        --(item L premise: definedness / identical refinement between flows)--> KL-4 premises consumed
KL-4 (not released; 820 s / 28 elaborations reserved) -> M-11 (mandatory OPEN)
Audit: structural transfers (items 2-8b) CONDITIONAL on D -> S1-F, TW=10, W48/W56, A-8 concrete, M-12, M-11 ctl/arr: AT RISK
```

## 3. Mandatory-criterion matrix (after Stage 4.14)

| criterion | status |
|---|---|
| M-1, M-3, M-9, M-10 | MET (accepted), unaffected by the audit |
| **M-12** | **MET, now CONDITIONAL:** its structural-correspondence basis (docs/343 items 8, 8b) depends on the unestablished definedness premise D. **AT RISK** until corrective evidence |
| M-2 | OPEN (docs/324; M2-A1 r3 / M2-A2 proposals only) |
| M-4 | account level established; **cell-level equality and finalization OPEN** |
| M-5 | **mandatory OPEN:** I-r at 3 sizes; I-l at 4x4 and 16x16; 64x64 base only |
| M-6, M-7 | as docs/294 |
| M-8 | safety met; M8-T step DUT_FAILURE retained; **M8-T / L / A carried to E3** |
| **M-11** | **mandatory OPEN:** KL-4 not released. The Stage 4.4 ctl / arr components are AT RISK (item L). Route C supplies KL-4's premises at 4x4, subject to item L |
| D-3 | I-1 established (tied); **I-2 OPEN** |
| XK-0 | 4x4 (E2, NA-K); **larger sizes OPEN** (KL-3 not released) |
| D-K′ | KL-0 (3 sizes) and the KL-2 control established; **KL-1, KL-2 NOT ESTABLISHED;** KL-4's two premises established at 4x4 by direct reproof (Route C); KL-3 and KL-4 not released |
| A-8 (Stage 3), S1-F (Stage 1) | **AT RISK** (docs/343) |
| NA-K / IO-K / L-1a / L-1b / OB-8 | upstream obligations, **unchanged** |
| Stage 4 | **NOT ACCEPTED** |

## 4. Applicability matrix (additions)

| evidence | engine | environment | applies to |
|---|---|---|---|
| Route C (`s414c_*`) | intermediate, control abstraction | `fc_top_lwk.sv`: live writes, L-1a, no NA-K, `PD_RST_FREE`, `g` cut | the lifecycle list and `S42_DR` as reachable-state invariants at 4x4. **Not** KL-1 / KL-2 / S / T / M-11 / KL-4. Use in KL-4 needs item L |
| A1 `a1:cs` model checks (P-1 to P-8 passed) | E2 / mutant two-copy | kl_top (tied writes) | that model only; no KL statement |
| docs/343 classes | the audited items | as listed | the AT RISK conclusions are not withdrawn; they need corrective evidence or the definedness premise |

## 5. Unsupported premises and review limitations

**Unsupported premises:**
- **A1 needs a semantically sound normalisation** of structurally different but equivalent cells: zero-extended comparison operands, at least. That needs its own preregistration and review.
- **Route C's use in KL-4** needs the item L premise.
- **The audited transfers** need D.

**Review limitations:**
- **R-23:** its three follow-up changes (N-a, N-b, N-c) were not re-reviewed.
- **R-24:** found and fixed three Route C defects that would have wasted controls.
- **The audit inventory** was gathered by a helper agent and sampled (not exhaustively re-derived) by R-24.
- **The A1 diagnosis** of the failed control (docs/344 section 1) is the author's, from the retained netlist, and is unreviewed.

## 6. Decisions requested

| # | decision |
|---|---|
| S414-1 | Accept the A1 result: `s414_cs_4x4k4` INFRA_FAILURE (the soundness gate passed on its model; the exact-structure comparison defeated by a one-copy width reduction, `mx_stream_p.v:403`); KL-1 / KL-2 NOT ESTABLISHED; 0 s; 1 elaboration |
| S414-2 | Decide A1's continuation. Recommended: **A1-N**, a reviewed and preregistered normalisation rule in the comparator. An unsigned `$lt` / `$le` / `$gt` / `$ge` / `$eq` / `$ne` operand with constant-0 high bits is keyed as the narrower operand (zero-extension equivalence; signed cells excluded). The rule is to be justified from the cell semantics of `smt2.cc`, unit-tested, and then used to **re-analyse the retained `a1:cs:4x4k4` final netlist with no new elaboration**. Then the remaining 4x4 checks within the 4 remaining elaborations and 180 s. **Alternatively,** stop the structural route for KL-1 / KL-2 |
| S414-3 | Accept Route C as establishing KL-4's two premises at 4x4 on the intermediate, subject to the item L premise for their use in KL-4; KL-4 remains unreleased |
| S414-4 | Accept the audit's classifications, and direct whether corrective evidence for the AT RISK conclusions (S1-F, TW = 10, W48 / W56, A-8 concrete, M-12, M-11 ctl / arr) is to be planned |
| S414-5 | Keep docs/324 as the controlling Architecture handoff |

## 7. Stop

Stopped for review. **Not done:**
- any further A1 elaboration or re-analysis;
- KL-3 or KL-4;
- Route B;
- corrective audit evidence;
- any merge, Stage 4 acceptance or Stage 5.
