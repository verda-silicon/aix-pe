# 309. PE-2 E3: per-criterion E2-to-E3 applicability matrix, the exact E3 verification sequence and the proposed budget. PROPOSAL, not authorized

> Status: **PROPOSED** (owner, docs/304 section 4). **No evidence transfers automatically.** Each E2 result is classified as below; none of the E3 checks exists or is authorized. **Expired or unused E2 allocations are not reused:** the budget of section 4 is a new request. E2 `b1e0f11` unchanged; the E3 package is docs/307, M2-A1 docs/308.

## 1. Classes

| class | meaning |
|---|---|
| **R** re-run | the statement is unchanged; the E2 result is NOT evidence for E3, the same statement must be proved on E3 (new names, new models) |
| **S** restate | the statement reads a signal whose meaning changes (offer source, timing); a restated property is proved on E3 |
| **X** replaced | the E2 statement does not apply to E3; a different obligation replaces it |
| **N** new | an E3 behaviour without an E2 counterpart |
| **E2** E2-only | stays as E2 evidence (its scope), with no E3 claim |

Deltas: **K′** = D-K′ (local whole-shape check), **HS** = D-HS (HS-A), **CL** = D-CLEAN (SQR).

## 2. Per-criterion matrix

| criterion | E2 status (after Stage 4.7) | deltas touching it | E3 class and obligation | environment on E3 |
|---|---|---|---|---|
| **M-1** legacy tied-off compatibility | MET (accepted) | HS (offer path), K′ (illegal shapes now refused) | **R** on legal shapes: tied-off E3 against `mx_stream` / ENG-R. Illegal shapes: **N** (KL-2), outside the M-1 domain (KXI-6) | NA-K for the comparison only |
| **M-2** single-job compatibility (cycle identity with ENG-R) | OPEN (L3, output data); M2-A1 **proposed** (docs/308), not recorded | HS, K′, CL | **X**: X-6 (cycle identity, FULL unrestricted, SPLIT under the CLR-3 restriction, failed launches included), X-6a; X-7 only after M2-A1 is recorded. **CL conflicts with CLR-2 under `stall[p]` with only squashed work (CL-3)**: until CL-3 is answered, X-6 for E3 with D-CLEAN would need that class excluded, which no decision permits | legal shapes (KXI-6) |
| **M-3** product lifecycle | MET (accepted) | HS (retirement at acceptance), CL (cleanup timing) | **R**: the lifecycle list (`e2_lc2`, 16 S4_LC lines) on E3; `row_fire` keeps its meaning (acceptance or discard) | tied, then live (LC-W) |
| **M-4** K accounting, local legality | account level established; cell-level equality and finalization OPEN | K′ (shape check added beside the K checks) | **R** (K group, 3 sizes); **S**: the acceptance conditions (CMB) restated with `shp_ok` conjoined | without NA-K for the CMB acceptance conditions (they are local) |
| **M-5** accumulator overflow safety | head lemma (3), I-r (3), I-l (4x4, 16x16; **64x64: Q-1 base PASS, step TIMEOUT**), finalization OPEN (M8-L) | CL (squashed run-out under stall), K′ | **R**: m5h3, I-r, I-l, finalization. CL changes when terms enter rows only for squashed work (discarded rows), so B-1 to B-9 are unchanged in statement | tied, then live |
| **M-6** reference lifetime and scale association | partly (M6-L0 3, M6-L2 16/64, derivation 16, M6-FL 16/64); frame, 64x64 derivation, temporal association OPEN | HS (the scale is read at conversion, held in HS_p) | **S**: `m6_der`, `sc_scale`, `sc_assoc` at the conversion cycle; **N**: X-1 (HS_p holds the derived words unchanged until acceptance; BRA-1, BRA-8). Lifetime (LT-1 to LT-3): **R**; the slot stays valid to acceptance, so `end_ref` / `rret` timing is the acceptance cycle | tied |
| **M-7** refusal and not-ready have no effect | 4x4 accepted; 16x16 OPEN | K′ (a new refusal reason) | **R** (two-run form) plus **N**: KL-2 (illegal shape refused, frame property over both partitions) | KL-2 assumes nothing about the shape |
| **M-8** failed launch, invalidation, abort; progress | safety MET; M8-K established; **M8-T step fails (CTI diagnosed: n = 0 staged, docs/306 section 1)**; M8-L, M8-A not run | HS (retirement at acceptance), CL (cleanup advances under stall), K′ (n ≥ 1 locally) | **R**: M8-T (with the shape lines of RF-1b), M8-K, M8-L; **S**: M8-A ranks counted in `enq[p]` cycles with the SQR bound (PR-4, PR-5); **N**: PR-1, PR-2 (service bounds, engine-enabled) | on E3 the shape lines hold **without NA-K** (K′) |
| **M-9** no successful result of an invalid product | MET (accepted) | HS (capture of a row of a faulted product must be impossible) | **R**; plus the BRA-7 point: a faulted product's rows are `snf`, never final, so never captured (X-5) | tied |
| **M-10** bounded multi-K differential | MET (accepted; simulation) | HS, K′, CL | **R** by simulation on E3 (not authorized in this release) | — |
| **M-11** partition independence | MANDATORY OPEN: ctl, arr (4x4) established; RF-2 out TIMEOUT; mem P1, buf TIMEOUT | HS (HS_p in P's state), K′ (removes the k / m / n dependence), CL | **R** with HS_p classified into P's `ctl` / `buf`; **X**: the grant is no longer cut: it reads `want_n`, `hsv`, `rr` only, and its independence of q's consumer is X-8; **N**: KL-4 (the out component, decomposed, without NA-K) | **without NA-K** (K′), with L-1a |
| **M-12** concrete-engine applicability | MET (accepted) | all | **R**: STR at 64x64 on E3 | — |
| **VR-1** (AM-31 conformance to E4-102) | held until M8-L | HS (`rret` at the acceptance of the last row) | **R** after M8-L on E3 | tied |
| **I-1** interlock completeness (D-3) | established at 3 sizes, tied writes, ILK-0 assumed | HS (contexts released at acceptance, later than E2's drain only under contention) | **R**: ILK-0 then I-1 on E3; live writes: **N** (not established on E2 either) | tied, then live |
| **I-2** local write decode | OPEN (two control timeouts; zero-margin diagnosis, docs/306 section 4) | none (write side unchanged) | **R** only after it is established on E2 (the write path is identical; the E2 result would then be re-checked on E3 as a structural identity of the write block, STR) | live |
| **XK-0** token index bound | 4x4 established; 16x16 base, step, control; cover OPEN; 64x64 not run | K′ | **N**: KL-3, XK-0 on E3 **without NA-K** (shape bounds dropped from the environment), 3 sizes, with the separate covers of docs/306 section 3 | L-1a only |
| **live writes (LC-W)** | list established at 3 sizes; covers incomplete (5 of 6 cells at 4x4); every other model tied | none on the write side | **R** for the list on E3; every other E3 model first tied, then live where its E2 analogue ran live | L-1a |
| **D-HS** new behaviour | — | HS | **N**: X-1 (held words unchanged), X-2 (offer source and withdrawal only by abort or reset), X-3 (ownership, `dr`, retirement and `done` only at acceptance), X-4 (PR-1, PR-2 bounds), X-5 (precedence reset > acceptance > abort > capture; empty HS at a mode change; no capture of squashed or `snf` rows), X-8 (the grant reads no `out_ready`, `stall`, `conflict`) | tied |
| **D-K′** new behaviour | — | K′ | **N**: KL-1 (legal identity with E2), KL-2 (refusal, frame), KL-3, KL-4 | KL-2 to KL-4 without NA-K |
| **D-CLEAN** new behaviour | — | CL | **N**: CL-a (`enq[p] = enp[p]` whenever `stall[p] = 0`: cycle identity with the E2 + K′ + HS engine there), CL-b (no non-squashed job launches while `stall[p]`), CL-c (the SQR bound), CL-d (no `own` set for a retired slot) | tied |

**Local shape-check evidence versus the upstream obligations (kept apart):**
- **On E3, without NA-K's extent assumption:** KL-1 to KL-4, XK-0 (KL-3), the shape lines of M8-T, M-11 (KL-4). These show that E3's isolation and progress do not depend on the issuer presenting legal shapes.
- **Still open upstream, not discharged by any of them:** **IO-K** (XOM-44: the integrated admission path presents the shapes and lengths the compiler meant) and the **loader obligations** (L-1 / OB-8, XOM-35: legal live-write indices `a_lw_*`, destination ownership, the interlock honoured). Every E3 model with live writes still assumes L-1a.

## 3. The exact E3 verification sequence

Each phase starts only when every check of the previous phase it depends on is established. Within a phase the order is as listed; sizes 4x4, then 16x16, then 64x64 where the E2 analogue completed. Every phase is preregistered and reviewed by a non-author on the actual models before execution; one chain per obligation; no retry.

| phase | engine | checks | gate to the next phase |
|---|---|---|---|
| **P0** | — | release decision: D-K′ (now), D-HS and D-CLEAN (after CL-3, CL-1b, PLS-6 and M2-A1 are answered) | owner |
| **P1** | E2 + D-K′ intermediate (`mx_stream_pk`) | build and lint (first build of the candidate); KL-2 (4x4, 16x16, 64x64); KL-1 (4x4, 16x16, 64x64); then KL-3 (XK-0 without NA-K, 3 sizes, separate covers); KL-4 (RF-2 decomposition without NA-K, 4x4) | KL-1, KL-2 established at 3 sizes; KL-3 at 4x4 at least |
| **P2** | E3 (K′ + HS) | X-2, X-5, X-3, X-8 (4x4, 16x16); X-4 (4x4); X-1 (4x4, 16x16); X-6 (4x4, 16x16, then 64x64 where e2_pm1 completed) | X-2 to X-5 and X-8 at 4x4 and 16x16; X-6 at 4x4 |
| **P3** | E3 | re-runs (class R): lifecycle list (tied, then live), `s42_dr`, ILK-0, I-1, m5h3, I-r, I-l, K group, M6 lifetime, M-6 restated, M8-T (+ shape lines), M8-K, M8-L, then VR-1 | each on its E2 sizes |
| **P4** | E3 | M-11 with HS_p in P's state; X-8 in the relation; the out component by the docs/306 decomposition | M-11 part B |
| **P5** | E3 + D-CLEAN | CL-a to CL-d; M8-A with the SQR ranks (PR-4, PR-5) | — |
| **P6** | E3 | X-7, only after the owner records M2-A1 | — |
| **P7** | E3 | functional simulation regression (M-1, M-10 by DIF); synthesis for M-12 / area | — |

## 4. Proposed budget (a NEW request; nothing here is authorized)

| phase | solver (s) | simulation runs | synthesis / builds | basis |
|---|---|---|---|---|
| P1 (K′) | 1,000 (KL-2 90; KL-1 450; KL-3 240; KL-4 220) | 0 | 3 elaborations (lint, two model builds) | E2 costs: `e2_pm1` class at 4x4 / 16x16 / 64x64; XK-0 and RF-2 plans (docs/306) |
| P2 (HS) | 1,600 (X-1 to X-5, X-8: 600; X-6: 1,000) | 0 | 2 | docs/297 section 6 estimates, E2 relational costs |
| P3 (re-runs) | 2,400 | 0 | — | the E2 costs of the same checks (ledger), with a 1.5 margin, no retry |
| P4 (M-11) | 900 | 0 | — | Stage 4.4 / 4.6 M-11 costs |
| P5 (CLEAN) | 500 | 0 | 1 | M8-A plan |
| P6 (X-7) | 600 | 0 | — | — |
| P7 | 0 | 120 | 2 synthesis | Stage 4 simulation campaign (236 runs for the whole engine; about half re-run) |
| **total** | **7,000** | **120** | **6 + 2 synthesis** | |

- Each phase is a separate allocation; **no transfer between phases**; each phase stops at its own gate.
- E2's remaining reserve (1,765.2 s) and the MA-7 / R45-I balances are **not** used for E3.
- If the owner releases P1 alone first (D-K′ only), the request is 1,000 s and 3 elaborations.
