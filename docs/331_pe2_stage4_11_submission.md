# 331. PE-2 Stage 4.11 submission

> Status: **SUBMISSION, stopped for review** (owner, docs/327).
> - **Branch:** `pe2/stage4.11` from `e6758d1`; not merged.
> - **Engines:** E2 `b1e0f11` and the intermediate unchanged. No E3 implementation.
> - **Not done:** simulation, synthesis, a second solver, a retry, a resumption, remote CI.
> - **Stage 4 is not accepted. Stage 5 is not authorized.**
> - **Records:**
>   - decision docs/327;
>   - preregistration docs/328 (`df46da7`, review R-20, two blocking findings fixed);
>   - results docs/329 (ledger `3e41f02`);
>   - KL-4 premise-transfer assessment docs/330.
> - **Renumbering:** docs/328's plan reserved docs/331 for the KL-3 preregistration. KL-3 is not released, so docs/331 is this submission.

## 0. Summary

| item | result |
|---|---|
| **S410-1** | recorded (docs/327): KL-0 (3 sizes) and the KL-2 control accepted; KL-1 / KL-2 NOT ESTABLISHED; the lapsed budget expired |
| **construction** (S410-2) | preregistered and reviewed (docs/328). The structural theorem S is an exact hash-consed correspondence of E2 and the intermediate cut at `acc`, for every state and every input, not a yosys equivalence pass. The boundary lemmas B1 / B2 run in cycle 0 of an arbitrary equal pair. The composition into the **original** KL-1 / KL-2 statements is written out (docs/328 section 3). Three controls |
| **execution** | **the first 4x4 check (C-S) stopped as INFRA** before any comparison, on a harness defect: the loader used the plain module name, and yosys stores the `$paramod` name after `chparam` (docs/329 section 2). 0 solver-seconds; 1 of 6 4x4 elaborations; five 4x4 checks NOT_RUN; 16x16 and 64x64 not started |
| **what is established** | **nothing new.** The structural correspondence map is not produced, and there are no matched or unmatched cones to report |
| **S410-3** | the KL-4 premise-transfer assessment is prepared (docs/330): Route A (structural correspondence plus a live-write extension of the boundary lemmas, no solver time), with Routes B and C as bounded fallbacks. KL-3 is not released (KL-1 / KL-2 not established). KL-4 not released |
| **Architecture** | docs/324 remains the controlling handoff (AQ-2b, AQ-3, AQ-5 to AQ-10); the contracts remain proposals |

## 1. Exact ledger

| allocation | check | class | solver s | elaborations |
|---|---|---|---|---|
| S411-4 (180 s, 6) | `s411_cs_4x4k4` | INFRA_FAILURE | 0.0 | 1 (`st:e2mut:4x4k4`, FAILED, wall time 2.3 s) |
| | `s411_st_4x4k4`, `s411_cb1_4x4k4`, `s411_cb2_4x4k4`, `s411_b1_4x4k4`, `s411_b2_4x4k4` | NOT_RUN (batch stopped) | 0 | 0 |
| S411-16 (240 s, 6), S411-64 (480 s, 6) | — | not started | 0 | 0 |

**Cumulative solver time:** 4,926.4 of 10,393 s (unchanged).

## 2. The proof-composition argument and the correspondence map

- **The argument:** docs/328 section 3, from theorem S (section 2.1), B1 and B2 (section 2.2), with the environment mapping:
  - writes tied;
  - the shared registered `out_ready`;
  - the `out_data` / `out1_data` exclusion;
  - the E-7 timing and the arbitrary-state premise (no `init` values).
- **The trusted-tool premise** (yosys passes are semantics-preserving) is stated, and the register list and parameters of every solver model are checked against the structural model (R-20 finding 2).
- **The map** (per-bit classification, register list, cell counts, netlist hashes) is what `s411_st_<size>` writes. **It has not been produced:** the batch stopped before it.

## 3. Mandatory-criterion matrix (after Stage 4.11)

**Unchanged from docs/326 section 3**, except these rows:

| criterion | status |
|---|---|
| D-K′ | domain accepted; KL-0 established (3 sizes); KL-2 control established; **KL-1, KL-2 NOT ESTABLISHED** (the Stage 4.10 timeouts preserved; the structural construction preregistered, not executed past a harness defect); KL-3 not released; KL-4 not released, with its premise transfer assessed (docs/330) |
| M-5, M-11, Stage 4 | **OPEN** (nothing declared closed) |

## 4. Applicability matrix (additions to docs/326 section 4)

| evidence | engine | environment | NA-K | sizes | applies to |
|---|---|---|---|---|---|
| theorem S (when established) | E2 against the intermediate, each alone | **every input value** (live writes included), every state | not used | per size | the relation of the two engines behind `acc`; the basis of the KL-1 / KL-2 composition and of docs/330 Route A |
| B1 / B2 (when established) | two-copy `kl_top.sv` | **writes tied**, arbitrary equal state, cycle 0 | B1 assumes it, B2 does not | per size | KL-1 / KL-2. **Live writes only through docs/330 T-2** (a cone argument, or Route B) |
| tied-write KL-1 / KL-2 | — | — | — | — | **do not establish** the live-write premises of KL-4 (docs/327 section 5) |

## 5. Decisions requested

| # | decision |
|---|---|
| S411-1 | Accept the Stage 4.11 result: `s411_cs_4x4k4` INFRA_FAILURE (a harness defect in the structural loader); nothing of KL-1 / KL-2 established; 0 solver-seconds; 1 of 6 4x4 elaborations used |
| S411-2 | Authorize **S411-R** (docs/329 section 4):<br>• the corrected loader, with a new review;<br>• the re-analysis of the retained `st:e2mut:4x4k4` netlists (sha256 recorded in docs/329) with **no new elaboration**;<br>• the remaining 4x4 checks under new names with the **5 remaining 4x4 elaborations** and 180 s;<br>• 16x16 and 64x64 as preregistered.<br>**Acknowledge the counting unit** (one structural run of a pair = one elaboration; R-20 finding 10) |
| S411-3 | KL-4 premises: adopt Route A of docs/330 (no solver time; needs S, B1, B2 at 4x4, the `g` datum and the written theorem T), with Route B (≤ 100 s, 4 elaborations) or Route C (≤ 140 s, 4 elaborations) as preregistered fallbacks. KL-4 stays unreleased until one route establishes both premises |
| S411-4 | Keep docs/324 as the controlling Architecture handoff |

## 6. Stop

Stopped for review. **Not done:**
- any analysis of the retained netlists;
- any further elaboration or solver run;
- KL-3 or KL-4;
- any merge;
- any Stage 4 acceptance;
- Stage 5.
