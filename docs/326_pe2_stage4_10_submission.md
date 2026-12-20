# 326. PE-2 Stage 4.10 submission: P1a-R results, the Architecture handoff, and the revised proof-dependency, criterion and applicability matrices

> Status: **SUBMISSION, stopped for review** (owner, docs/322).
> - **Branch:** `pe2/stage4.10` from `1cf044d`; main not merged; no production default changed.
> - **Engines:** E2 `b1e0f11` and the intermediate unchanged. No E3 implementation.
> - **Not done:** simulation, synthesis, a second solver, a retry, a resumption, remote CI.
> - **Stage 4 is not accepted. Stage 5 is not authorized.**
> - **Records:** decision docs/322; preregistration docs/323 (`b5fb5fd`, review R-18); handoff docs/324; results docs/325; ledger `0e69774`.

## 0. Summary

| item | result |
|---|---|
| **S49-1** | recorded (docs/322): the RF-1b diagnosis is accepted within its 4x4 environment. **The original failure is retained, and the diagnosis is not a progress proof.** M8-T, M8-L and M8-A are carried to E3, with the head lemma re-established there (or correspondence evidence given) before it is assumed |
| **P1a-R** (41.3 s, 5 model elaborations) | **control EXPECTED_NEGATIVE**: `u_out` only, cause attributed at step 0, the stored model.<br>**KL-0 PASS at 4x4, 16x16 and 64x64.**<br>**KL-1 and KL-2 TIMEOUT at 4x4** (step 2, 20 s), their larger sizes NOT_RUN |
| **P1b** | **NOT RELEASED** (docs/323 section 3). The arithmetic is reconciled in the unreleased draft (430 + 820 = 1,250 s; 115 s unallocated and unusable; 41 elaborations) |
| **S49-4** | **handoff prepared:** docs/324 requests dispositions of AQ-2b, AQ-3, AQ-5 to AQ-10, sending docs/319 and docs/321 section 4. **To be delivered by the owner (aix-arch is read-only to the PE).** M2-A1 r3, M2-A2 and D-A / DF-1 remain proposals |

## 1. Exact ledger (lines 1,487 to 1,505)

| check | class | cost (s) |
|---|---|---|
| `s410_kl2c_4x4k4` | EXPECTED_NEGATIVE | 1.0 |
| `s410_kl0_4x4k4`, `_16x16k128`, `_64x64k128` | PASS, PASS, PASS | 0.1, 0.1, 0.1 |
| `s410_kl1_4x4k4` | TIMEOUT | 20.0 |
| `s410_kl2_4x4k4` | TIMEOUT | 20.0 |
| `s410_kl1_16x16k128`, `s410_kl1_64x64k128`, `s410_kl2_16x16k128`, `s410_kl2_64x64k128` | NOT_RUN (prerequisite) | 0 |

| allocation | ceiling | used | unused |
|---|---|---|---|
| P1A (P1a-R part) | 574.1 s; 9 model elaborations | **41.3 s; 5 elaborations** | 532.8 s; 4 elaborations: **lapse** (no transfer, no retry) |
| P1b | 1,365 s; 41 elaborations (conditional) | 0 | not released |
| **cumulative** | 10,393 | | **4,926.4 used** |

## 2. Proof-dependency matrix (revised)

| result | depends on | status of the dependency |
|---|---|---|
| KL-0 (3 sizes) | nothing (combinational; no assumption) | — |
| KL-1 at 16x16, 64x64 | KL-1 at 4x4 | TIMEOUT: NOT_RUN |
| KL-2 at any size | the KL-2 control; the smaller sizes | control established; 4x4 TIMEOUT |
| transfer of E2's NA-K lemmas to the intermediate without NA-K (reachable states) | **KL-1 and KL-2 together**, and only for the environment they cover (writes tied) | **not available** (KL-1, KL-2 not established) |
| KL-3 (XK-0 and row bounds, live writes) | P1a-R release; KL-3 control; size escalation; the 64x64 checks on every 16x16 cover | not released |
| KL-4 (RF-2 without NA-K) | KL-3 at 4x4 (XK-0 assumed); **the lifecycle list and `S42_DR` on the intermediate** (not established anywhere on it; a live-write KL-1 / KL-2 would be needed) | not released; scope condition recorded in the draft |
| M8-T progress on E3 | ILK-0, the shape lines, **the head lemma `S42_M5H` re-established on E3** (or correspondence evidence), S49-1 | E3 not built |
| M8-L, M8-A on E3 | M8-T on E3 | — |
| M-11 (E2) | RF-2 decomposition; E2 execution stopped (S48-3); `en0` and four controls preserved | OPEN |
| M2-A1 / M2-A2 evidence | Architecture dispositions (docs/324); C-LDR premise (CLB-5) | proposals |

## 3. Mandatory-criterion matrix (E2, after Stage 4.10)

| criterion | status | change in Stage 4.10 |
|---|---|---|
| M-1, M-3, M-9, M-10, M-12 | MET (accepted) | — |
| M-2 | OPEN, unamended; M2-A1 r3 and M2-A2 proposals sent for r7 | handoff docs/324 |
| M-4 | account level established; cell-level equality and finalization OPEN | — |
| M-5 | **mandatory OPEN**: I-r 3 sizes; I-l 4x4, 16x16; 64x64 base-only | — |
| M-6, M-7 | as docs/294 | — |
| M-8 | safety MET; M8-K established; **M8-T step DUT_FAILURE retained**; the CTI diagnosis accepted within 4x4 (S49-1), **not a progress proof**; M8-T / L / A carried to E3 | S49-1 recorded |
| M-11 | **MANDATORY OPEN**; E2 RF-2 stopped; KL-4 not released | — |
| D-3 | I-1 established (tied); I-2 OPEN | — |
| XK-0 | 4x4 established (E2, NA-K); the 16x16 covers and 64x64 carried into KL-3, which is not released | — |
| D-K′ | domain accepted (DKP-1); **KL-0 ESTABLISHED (3 sizes)**; the KL-2 control established; **KL-1, KL-2 NOT ESTABLISHED (4x4 TIMEOUT)**; KL-3, KL-4 not released | P1a-R |
| NA-K / IO-K / L-1 | NA-K named E2 assumption; IO-K and the loader legality (L-1a / L-1b / OB-8) upstream obligations, **unchanged** | — |
| D-2 / E3 | proposals only (AQ-9) | — |

**Nothing is declared closed:** M-5, M-11, D-K′ and Stage 4 stay open.

## 4. Applicability matrix: to which engine and environment each piece of evidence applies

| evidence | engine | environment | NA-K | sizes | applies to E3? |
|---|---|---|---|---|---|
| KL-0 | intermediate (`mx_stream_pk`) | `fc_top_pk.sv`, writes tied, reset free, shape free | not assumed | 4x4, 16x16, 64x64 | only if E3 carries `shp_ok` unchanged (D-K′ text) and the property is re-run on E3 (class R) |
| KL-2 control | E2 (two copies) | `kl_top.sv`, writes tied, one step from an equal state | not assumed | 4x4 | no (a control of the KL-2 harness) |
| E2 lemmas (lifecycle list, `S42_DR`, ILK-0, XK-0, head lemma) | E2 | as established (tied / live writes) | **assumed** | as recorded | **no automatic transfer**: re-establish on E3 or give correspondence evidence (S49-1) |
| KL-1, KL-2 | — | — | — | none | nothing to transfer |
| M8-T diagnosis | E2 | `fc_top_p.sv`, 4x4 | assumed | 4x4 | no: a diagnosis, not a proof |
| contracts r3 (docs/319) | — | — | — | — | proposals; nothing applies until the Architecture's dispositions and the owner's recording |

## 5. Decisions requested

| # | decision |
|---|---|
| S410-1 | Accept the P1a-R results within scope: KL-0 established at three sizes, the KL-2 control established, **KL-1 and KL-2 not established** (TIMEOUT), P1b not released |
| S410-2 | Either release **P1a-D** (docs/325 section 4: KL-1 / KL-2 decomposed by register class at 4x4 first, limits from this round's measurement), or the structural-equivalence alternative for KL-1, or close D-K′ evidence at KL-0 for this stage |
| S410-3 | P1b (the draft in `docs/fragments/325_p1b_draft/`): only after KL-1 and KL-2 are established; the draft would need review R-19 and a committed preregistration first |
| S410-4 | Deliver docs/324 (with docs/319 and docs/321 section 4) to the Architecture owner for r7 |

## 6. Stop

Stopped for review. **Not done:**
- any merge;
- any Stage 4 acceptance;
- any rerun, retry or resumption;
- any use of the lapsed 532.8 s or the 4 unused elaborations;
- P1b;
- any E2 change;
- any E3 build;
- Stage 5.
