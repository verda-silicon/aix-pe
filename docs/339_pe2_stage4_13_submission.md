# 339. PE-2 Stage 4.13 submission

> Status: **SUBMISSION, stopped at the soundness gate** (owner, docs/337 section 2).
> - **Branch:** `pe2/stage4.13` from `e711483`; not merged.
> - **Engines:** E2 `b1e0f11` and the intermediate unchanged. No E3 implementation.
> - **Not done:** analysis, elaboration, solver run, simulation, synthesis, a retry, remote CI.
> - **Stage 4 is not accepted. Stage 5 is not authorized.**
> - **Records:** decision docs/337; the U-1 / U-2 gate record docs/338, with non-author review R-22 (four blocking findings fixed).

## 0. Summary

| item | result |
|---|---|
| **S412-1** | recorded (docs/337) |
| **U-1** | established from the yosys 0.71 source of the binary's revision (`5628c132`, tied to the Homebrew formula's checksum) and the retained artifacts:<br>• the SMT back end encodes every literal x and z as the **fixed** value 0;<br>• but `opt_expr` (even with `-keepdc`) and `wreduce` rewrite cells with x inputs **before** the encoding;<br>• in the boundary models, kl_top's tied writes make mux selects constant and release x into such cells (a firing `$gt` site is demonstrated) |
| **U-2** | **NOT MET.** A shared-x comparator gives equality of the 4-valued functions. The solver models agree with that only where a cone is defined. A conservative taint analysis finds 106 flip-flop cells per engine, and several compared outputs, that may be x in arbitrary states. **No sound structural premise exists, so the recovery stops** |
| **U-3, R-22, retained control** | U-3 not implemented (no rule to test). R-22 reviewed the gate record. **The authorized re-analysis is unused** |
| **remaining checks** | not started; ceilings untouched |
| **Route A / T** | unchanged and unevaluated; no fallback selected |
| **KL-3, KL-4** | not released |

## 1. Exact ledger

**Nothing ran in Stage 4.13.** The formal ledger and the elaboration ledger are unchanged from Stage 4.12 (`b30791a`).
- **Solver time:** 0 s; cumulative 4,926.4 of 10,393 s.
- **Elaborations:** S411-4 1 of 6 used (5 remain); S411-16 0 of 6; S411-64 0 of 6.
- **Preserved:**
  - `s411_cs_4x4k4` INFRA (loader);
  - `s412_csr_4x4k4` INFRA (x / z rule);
  - the Stage 4.10 TIMEOUTs;
  - every retained hash (docs/338 section 6);
  - the Stage 4.12 diagnostic recomputation, as diagnosis only.

## 2. Proof-dependency graph (after Stage 4.13)

```
[U-2 gate: shared-x premise NOT established] ── blocks ──► S (structural, docs/328 §2.1)
KL-0 (established, 3 sizes)
C-S re-analysis ............ unused (gate)
S ── not run ──► B1, B2 ──► KL-1, KL-2 (NOT ESTABLISHED) ──► KL-3 (not released)
S(4x4) + O-1..O-7 + B1/B2 + T-0 + T-4 ──► theorem T ──► KL-4 premises ── NOT EVALUATED ──► KL-4 (reserved, not released) ──► M-11
proposed: A1 (S on the final pre-SMT netlist of each boundary model; back-end premise only) replaces the docs/328 S for KL-1 / KL-2
```

## 3. Mandatory-criterion matrix (after Stage 4.13)

| criterion | status |
|---|---|
| M-1, M-3, M-9, M-10, M-12 | MET (accepted) |
| M-2 | OPEN (handoff docs/324; M2-A1 r3 / M2-A2 proposals only) |
| M-4 | account level established; **cell-level equality and finalization OPEN** |
| M-5 | **mandatory OPEN:** I-r at 3 sizes; I-l at 4x4 and 16x16; 64x64 base only |
| M-6, M-7 | as docs/294 |
| M-8 | safety met; the M8-T step DUT_FAILURE retained; **M8-T / L / A carried to E3** |
| M-11 | **mandatory OPEN:** depends on KL-4 (not released) |
| D-3 | I-1 established (tied); **I-2 OPEN** |
| XK-0 | 4x4 established (E2, NA-K); **larger sizes open** (KL-3 not released) |
| D-K′ | KL-0 established (3 sizes); KL-2 control established; **KL-1, KL-2 NOT ESTABLISHED.** The structural construction is blocked by three harness or semantic defects: the loader (4.11), the x / z rule (4.12), and the undefined-bit soundness gate (4.13) |
| NA-K / IO-K / L-1a / L-1b / OB-8 | upstream obligations, **unchanged** |
| Stage 4 | **NOT ACCEPTED** |

## 4. Applicability matrix (additions)

| evidence | applies to |
|---|---|
| docs/338 sections 1 to 3 | yosys 0.71 `5628c132` and the docs/328 / S411 flows only; another version or flow needs its own review |
| R-22's constant-propagation and taint analyses | **diagnosis only**, host scripts on the retained `st:e2mut` netlists; not acceptance evidence |
| earlier solver results (Stages 3 and 4) | each was proved on its own solver model, which needs no transfer. **Not assessed here:** earlier *structural* results that carried a netlist identity to separately optimised models, for example the Stage 2.1 control cone (docs/153) and the Stage 3 abstraction correspondence (docs/241). They may rest on the same kind of premise and are **flagged for review** (S413-5) |

## 5. Remaining unresolved obligations

- **The structural route's semantic premise** (docs/338), which blocks KL-1 / KL-2 at every size, and through them KL-3.
- KL-4 premises (theorem T), KL-4, M-11.
- M-5 (64x64 I-l step), M-2, cell-level M-4, D-3 I-2, M8-T/L/A, XK-0 at the larger sizes.
- **Upstream:** NA-K / IO-K, L-1a / L-1b / OB-8, AQ-2b, AQ-3, AQ-5 to AQ-10 (docs/324, controlling).

## 6. Decisions requested

| # | decision |
|---|---|
| S413-1 | Accept the gate result: the U-1 facts of docs/338; **U-2 not met**; the recovery stopped with nothing run; 0 solver-seconds; no elaboration; the authorized re-analysis unused |
| S413-2 | Choose the next construction: **A1** (recommended), or A2 to A5 (docs/338 section 5).<br>**A1 needs:**<br>• a new preregistration replacing docs/328 section 2.1 with the final pre-SMT comparison;<br>• the elaborated two-copy C-S control in place of the zero-elaboration re-analysis;<br>• a replacement for `build_bound`'s structural-report check;<br>• a non-author review.<br>All within 5 / 6 / 6 elaborations and 180 / 240 / 480 s, with the docs/328 solver limits unchanged |
| S413-3 | Decide how T's live-write correspondence is to be obtained under A1: the final-netlist comparison of the live-write premise models, within the Route B / C ceilings or a separate allocation |
| S413-4 | Keep docs/324 as the controlling Architecture handoff |
| S413-5 | Direct (or waive) a documentation-only review of whether earlier structural results (docs/153, docs/241 and any other netlist-identity transfer) depend on x-free logic |

## 7. Stop

Stopped for review. **Not done:** a comparator change, a re-analysis, any elaboration or solver run, KL-3 or KL-4, any merge, Stage 4 acceptance, Stage 5.
