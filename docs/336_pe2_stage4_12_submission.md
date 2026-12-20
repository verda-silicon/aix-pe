# 336. PE-2 Stage 4.12 submission

> Status: **SUBMISSION, stopped for review** (owner, docs/332).
> - **Branch:** `pe2/stage4.12` from `f63bac4`; not merged.
> - **Engines:** E2 `b1e0f11` and the intermediate unchanged. No E3 implementation.
> - **Not done:** simulation, synthesis, a second solver, a retry, a resumption, remote CI.
> - **Stage 4 is not accepted. Stage 5 is not authorized.**
> - **Records:** decision docs/332; preregistration docs/333 (`292bf38`, review R-21 with three blocking findings fixed and confirmed); results docs/334 (ledger `b30791a`); KL-4 premise-transfer status docs/335.

## 0. Summary

| item | result |
|---|---|
| **S411-1** | recorded (docs/332) |
| **S411-2, loader** | corrected and reviewed. **It worked on the retained netlists:** hashes verified before and after; identity, read-back and parameter ties all met; no loader finding |
| **S411-2, retained control** | `s412_csr_4x4k4` **INFRA_FAILURE**. The control's two injected deltas were found, but far more was unmatched. The cause is the comparator's preregistered x / z rule (docs/328, R-20 finding 4 (d)): the 1,896 `proc` don't-care mux inputs per engine are design-unique leaves, so every cone reading one is unmatched and FREE (docs/334 section 3) |
| **remaining checks** | NOT_RUN (batch stopped). 0 solver-seconds, **0 elaborations**; 5 of 6 remain at 4x4, and 6 / 6 at the larger sizes |
| **S411-3, Route A** | not evaluable without `s412_st_4x4k4`. T-0 and T-4 are met, T-3's text part is met, the rest is NOT EVALUATED. **No fallback selected** (docs/335) |
| **KL-3, KL-4** | not released |
| **S411-4** | docs/324 remains the controlling handoff; no contract approval inferred |

## 1. Exact ledger

| allocation | check | class | solver s | elaborations | wall s |
|---|---|---|---|---|---|
| S411-4 (180 s; 5 of 6 elaborations left) | `s412_csr_4x4k4` | INFRA_FAILURE | 0.0 | 0 (analysis) | 0.5 |
| | `s412_st_4x4k4`, `s412_cb1_4x4k4`, `s412_cb2_4x4k4`, `s412_b1_4x4k4`, `s412_b2_4x4k4` | NOT_RUN | 0 | 0 | — |
| S411-16, S411-64 | — | not started | 0 | 0 | — |

**Preserved:** `s411_cs_4x4k4` INFRA (Stage 4.11), the Stage 4.10 TIMEOUTs, and every earlier failure. **Cumulative solver time:** 4,926.4 of 10,393 s (unchanged).

## 2. Proof-dependency graph (after Stage 4.12)

```
KL-0 (established, 3 sizes) ............ reason B1/B2 are expected to hold, not a premise
C-S  s412_csr ──INFRA (x/z rule)──┐
                                  ▼
S    s412_st_<size> ── NOT_RUN ───┬──► B1 s412_b1_<size> (needs C-B1) ─┐
                                  └──► B2 s412_b2_<size> (needs C-B2) ─┴─► KL-1, KL-2 (docs/328 §3)  ── NOT ESTABLISHED
                                                                              │ at 4x4, 16x16, 64x64
                                                                              ▼
                                                                         KL-3 (430 s, 13 elab, R-19) ── not released
S(4x4) + O-1..O-7 + B1/B2(4x4) + T-0 + T-4 ──► theorem T (Route A) ──► KL-4 premises (list, S42_DR; live writes, no NA-K, g cut)
                                     │ fallback B (≤100 s) / C (≤140 s), exclusive   ── NOT EVALUATED
                                     ▼
                                   KL-4 (820 s / 28 elab, reserved) ── not released ──► M-11
```

## 3. Mandatory-criterion matrix (after Stage 4.12)

**Unchanged from docs/331 section 3 and docs/326 section 3**, except:

| criterion | status |
|---|---|
| D-K′ | KL-0 established (3 sizes); KL-2 control established; **KL-1, KL-2 NOT ESTABLISHED** (structural construction stopped twice by harness defects: the loader in 4.11, the x / z rule in 4.12); KL-3 and KL-4 not released; KL-4 premises not evaluated |
| M-5 | **mandatory OPEN:** I-r at 3 sizes; I-l at 4x4 and 16x16; 64x64 base only (step TIMEOUT). Nothing in Stage 4.12 addresses it |
| M-11 | **mandatory OPEN:** E2 RF-2 stopped; it depends on KL-4 (not released) |
| M-2 | OPEN (handoff docs/324; M2-A1 r3 / M2-A2 proposals only) |
| M-4 | account level established; cell-level equality and finalization OPEN |
| M-8 | safety met; the M8-T step DUT_FAILURE retained; not a progress proof |
| D-3 | I-1 established (tied); **I-2 OPEN** |
| XK-0 | 4x4 established (E2, NA-K); larger sizes via KL-3 (not released) |
| Stage 4 | **NOT ACCEPTED** |

## 4. Applicability matrix (additions to docs/331 section 4)

| evidence | applies to |
|---|---|
| the corrected loader (docs/333 section 1) | the identity of a retained or renamed engine netlist only; says nothing about correspondence |
| the diagnostic recomputation (docs/334 section 3) | **no evidence:** an unpreregistered variant of the comparator, used only to locate the cause |
| T-4, T-3 text part | the texts of the environments and properties; the netlist parts of T remain open |

## 5. Remaining unresolved obligations

- **The comparator's x / z rule** (docs/334 section 4), which blocks theorem S at every size.
- KL-1, KL-2 (S, B1, B2 at 4x4, 16x16, 64x64), and through them KL-3.
- KL-4 premises (theorem T, independently reviewed), then KL-4 itself and M-11.
- M-5 64x64 (the I-l step), M-2, M-4 cell level, D-3 I-2, M8-T/L/A (carried to E3), XK-0 at the larger sizes.
- **Upstream / architecture:** NA-K / IO-K, L-1a / L-1b / OB-8, AQ-2b, AQ-3, AQ-5 to AQ-10 (docs/324).

## 6. Decisions requested

| # | decision |
|---|---|
| S412-1 | Accept the result: `s412_csr_4x4k4` INFRA_FAILURE, caused by the preregistered x / z rule; the loader correction verified; nothing of KL-1 / KL-2 established; 0 solver-seconds; no elaboration used |
| S412-2 | Authorize **S412-R2** (docs/334 section 4):<br>• the x / z rule tied to the solver semantics (shared x constant), its soundness premise confirmed from the yosys source text or the retained solver models, with no toy run;<br>• a non-author review;<br>• a new re-analysis of the retained control (no elaboration);<br>• then the remaining checks within the unchanged ceilings (4x4: 5 elaborations, 180 s; 16x16 and 64x64 as preregistered) |
| S412-3 | Keep the Route A decision rule and its fallbacks unchanged; evaluate it after `s412_st_4x4k4` succeeds |
| S412-4 | Keep docs/324 as the controlling Architecture handoff |

## 7. Stop

Stopped for review. **Not done:** a further analysis, elaboration or solver run; any fallback; KL-3 / KL-4; any merge; Stage 4 acceptance; Stage 5.
