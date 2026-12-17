# 148. PE-2 Stage 2 review submission: Docker disposition, Stage 2 results, storage proposal, handoff references

> Status: SUBMISSION for the next review, under the owner's decision docs/143 ("PE-2 Stage 2 Entry Blocker Review and Partial Release"). Not a PASS. PE-1.5 stays CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN; the tag `pe1_5-conditional-closure` = `be36f63` is unchanged. Stage 3 is not started. Architecture A remains normative; Architecture B remains recommended and unapproved. No production default, normative contract, protected source, historical report or historical evidence was changed. All inherited integration obligations remain in force.

## 1. Docker disposition and evidence (docs/144; docs/138 unchanged)

| invocation | environment | outcome | record |
|---|---|---|---|
| 1 | established image | **FAILED** (preserved) | docs/138; `results/pe1_5_docker/logs/established__*.log` |
| 2 (retry) | established image + git | **FAILED** (preserved) | docs/138; `results/pe1_5_docker/logs/retry__*.log` |
| 3 | repaired image `tools/docker/pe1_5-repro.Dockerfile` | **PASS**: build, `make lint unit`, `make pe1_5d-reports` all exit 0 | docs/144 section 6; `results/pe1_5_docker/logs/repaired__*.log`; ledger `results/pe1_5_docker/ledger.jsonl` |

Three invocations were authorized and three were used; there is no fourth. The source was the immutable snapshot at `be36f63fb3f98ea52f68995a88927186bb12b0ee`, clean before and after. Lint: 59 of 59 configurations clean under Verilator 5.020; unit tests: 200 passed; the eight generated PE-1.5 documents are reproduced byte for byte.

**Which reproducibility obligation is satisfied, precisely.** The established fixed regression of the PE-1.5 closure snapshot (`make lint unit`, `make pe1_5d-reports`) passes, all commands exit 0, in a pinned Linux container with Verilator 5.020 and the ORIGINAL unmodified report tools. That is the Docker regression required by docs/137 as the prerequisite of the Stage 2 differential simulation, satisfied by the REPAIRED procedure. Not satisfied, not claimed: the original unmodified image (FAILED twice, stays so); any CI obligation (AC-38, AC-81: no CI result); x86-64 (the container is linux/aarch64); any acceptance criterion other than this regression. One deviation of the record is documented in docs/144 section 6: the image id recorded before execution differs from the one recorded at execution, because a rebuild with every layer cached produces a new attestation manifest; the layers and installed package lists were verified identical.

## 2. Environment and report-tool revisions

| | |
|---|---|
| base image | `ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391` (Ubuntu 24.04.5), linux/aarch64, Docker 28.4.0 |
| Verilator | 5.020 (Debian 5.020-1), retained |
| Python | 3.11.4, built from the python.org source archive (sha256 pinned in the Dockerfile): the version of the original compatible environment |
| Git | 2.43.0 |
| Yosys | 0.71 (`5628c13`), built from the release archive (sha256 pinned); Z3 5.5.0 (`z3-solver` 5.5.0.0) |
| Python packages | numpy 2.1.3, PyYAML 6.0.2, pytest 9.2.0 and their four dependencies, installed with `--require-hashes` from `tools/docker/pe1_5-repro.requirements.txt` |
| full record | `results/pe1_5_docker/repaired_environment.json` (installed package lists, versions, commands); docs/144 sections 1 and 4 |
| report tools | the ORIGINAL tools of the snapshot at `be36f63`. **No corrected report tool was written or used.** The historical tools and outputs are untouched |

**The Python 3.11 / 3.12 discrepancy (docs/144 section 2; `tools/pe1_5_sum_audit.py`, `results/pe1_5_docker/sum_audit.json`).** One cell of docs/87 is the sum of eight recorded one-decimal values whose exact decimal sum is 271.5, a rounding tie. Python 3.11 adds binary doubles left to right and obtains 271.49999999999994, printed as 271; Python 3.12 uses compensated summation and obtains 271.5, printed as 272. Of 24 float-sum sites in the nine report generators, exactly this one cell changes under compensated, `fsum` or exact-decimal summation; no other generated cell is affected. The repair restores Python 3.11 and so reproduces the historical value by the historical arithmetic; it does not select an arithmetic for its result. A deterministic policy for NEW reports is stated (exact decimal sum of the recorded literals, round half to even) and used by `tools/pe2_s2_report.py`; under it that cell would read 272. **Open for the owner:** the historical docs/87 says 271 where the exact sum of its own printed values rounds to 272; nothing was rewritten, and whether a separately versioned corrected report should be issued is the owner's decision.

## 3. Stage 2 results (docs/146, generated from `results/pe2_s2/ledger.jsonl`; preregistration docs/139; amendments docs/145 A-1, A-2, A-3)

**Why formal and synthesis could run before the Docker result (docs/145 A-1).** They use the host's Yosys and Z3 on the pinned sources and none of the container, Verilator, the bench or the report generators whose environment had failed. The differential simulation, which does depend on the simulator environment, was held until the third invocation passed.

| block | result |
|---|---|
| differential simulation | **52 of 52 preregistered runs PASS with zero differences from the baseline** (44 Stage 1 workloads at W = 56 against their W = 48 records: counters, expected-result, event and per-cycle files identical; 8 directed edge runs). 3 development runs PASS. H2-1 and H2-2 hold |
| formal, converter | ESTABLISHED: W = 56 on the sign-extended value equals W = 48 for every input; covers reached; canary found |
| formal, cell | bounded equivalence and capacity ESTABLISHED. The two preregistered k = 1 induction checks **NOT ESTABLISHED** (a defect of the preregistered depth, docs/145 A-2); contingency checks at k = 2 ESTABLISHED. The preregistered records are preserved and not upgraded |
| formal, whole engine | **NOT ESTABLISHED.** The control-preservation miter (4 x 4, KMAX = 4) **TIMEOUT** at 12 cycles (3,600 s), its covers TIMEOUT (900 s), the free-reset variant TIMEOUT at 10 cycles (3,600 s); canary found. `control_cone` NOT ESTABLISHED as recorded, because of two defects of the checking tool; post-processing of its saved output shows the intended content (117 identical public signals, none of them data) but does not change the record. No timed-out check was rerun |
| H2-3 | **NOT met as preregistered** |
| synthesis, matched pairs | cell: 91 -> 99 flip-flops, 2,356 -> 2,450 cells (+4.0 %); 8 x 8: +512 flip-flops, +1.6 % cells; 16 x 16: +2,048 flip-flops, +2.0 % cells; 64 x 64: +32,768 flip-flops (8 x 4,096 exactly), about +4 % cells (approximate counts), from `eng64_w48_rep` against `eng64_w56`; the first 64 x 64 W = 48 run failed in the tool (cause not established) and is preserved; it was repeated once under the preregistered contingency (b), docs/145 A-3 |
| structural triggers | **T-1 FIRES**: accumulator-to-accumulator depth +13.6 % (cell), +12.4 % (8 x 8), +13.5 % (16 x 16); the longest path ending in an accumulator grows 7 to 9 %. T-2, T-3, T-4, T-5 do not fire. H2-4 holds; H2-5 is not met for T-1 |

**Structural feasibility recommendation.** W = 56 at S = 24 passes the structural screen as a pure parameter change (no source edit, 8 flip-flops per cell, 2 to about 4 % more generic cells in the engine, unchanged critical path class, bit-identical behaviour on 52 workloads) with ONE OPEN ITEM: the accumulator feedback (carry) depth, +12 to 14 % in a flow that builds no fast adder. It is recommended as a candidate for a timing-capable evaluation, not for adoption; the production default stays W = 48.

**Physical feasibility limitations.** Generic synthesis only: no delays, no placement, no memory macros, no power. Frequency, area and the owner's physical targets are **NOT EVALUATED**; no depth or cell-count change is translated into a frequency or area figure. AC-76 is not closed. W = 64 was not implemented or synthesized.

**Carried, unchanged.** The Stage 1 formal obligation (S1-F) is NOT ESTABLISHED. Equivalence of W = 56 to the W = 48 engine does not establish the correctness of the historical baseline.

## 4. Storage audit and cleanup proposal (docs/147)

Nothing was deleted, moved or overwritten. `aix-pe/build` holds 59.3 GB, of which about 46.9 GB are compiled simulator artefacts. Proposed allowlist, tier 1, 39.58 GB, all compiler output that is rebuilt on demand and contains no log, counterexample, manifest or result:

| entry | path | GB |
|---|---|---|
| A1 | `build/auto_<10 hex>` (344 directories, no suffix) | 26.81 |
| A2 | `build/l1_unit/*` except `stim`, `stim_v2`, `mut` | 10.46 |
| A3 | `build/dmao_unit/*` | 1.66 |
| A4 | `build/l1_sv/*` except `work` | 0.54 |
| A5 | `build/own_unit`, `build/ing_unit`, `build/agent_unit` build trees | 0.11 |

Kept in every case: `build/pin_pe1_5`, `build/docker_pe1_5`, `build/auto/` (configurations), every workload directory, `build/pe2_s1`, `build/pe2_s2`, all logs. A1 + A2 alone (37.27 GB) exceed the target of about 30 GB. No external volume is attached. Stage 2 itself added about 4 GB of netlists and logs under `build/pe2_s2` (kept: evidence). `make clean` must not be used (it removes all of `build`). **Removal needs the owner's approval of named entries.**

**Found after the audit (docs/147 section 7).** The audit did not look at the per-user temporary directory. It holds 17.9 GB in 5,643 `tmp*` directories dated 2026-12-13 to 2026-12-17, working directories that the repository's synthesis helpers create with `tempfile.mkdtemp()` and never remove (copies of sources and a mapped netlist). They have random names and no record cites them. Proposed as entry A0, measured and sampled only, not yet enumerated file by file. The free space, 14 GiB at the audit, moved between about 9 and 28 GiB during the stage with swap (9 GB of swap files while the 64 x 64 runs were in memory).

## 5. Real-tensor phase R1 (docs/141)

**Blocked: storage not confirmed.** Qwen3-8B was not downloaded; nothing was run. The model, revision, numerical matrix and resource limits are unchanged. It can start once the owner has approved allowlist entries and the free space has been measured afterwards.

## 6. CI

**NO RESULT — ACCOUNT BILLING REFUSAL.** Exact message of the last attempted run (49992442545, commit `0df8b44`): "The job was not started because recent account payments have failed or your spending limit needs to be increased. Please check the 'Billing & plans' section in your settings". No job was triggered since. Commits pushed with `[skip ci]` and therefore WITHOUT any CI result: `d00d692`, `5849034`, `7f70fe8`, `c38022f`, `242192d`, `35ded4a`, `0064976`, and the commit that carries this document. Required: the account administrator resolves billing; then an explicit CI run on the candidate revision (the head of `main` at that time). The local unit tests and the Docker regression are not CI evidence and are not offered as a substitute.

## 7. Architecture handoff references for the independent `aix-arch` agent

Nothing was written to `aix-arch`; its branch, untracked directories and working tree were not touched. The `aix-arch` owner remains responsible for the numerical ADR and the normative metadata-producer contract.

| document (repository `aix-pe`, branch `main`) | pinned commit | blob |
|---|---|---|
| `docs/140_architecture_handoff_final.md` (entry point) | `5849034e560821c8795f4e047183860842a33f9a` | `48b4722a13e0c322639dcdcb02ec59d5256f3947` |
| `docs/125_pe2_conditional_numerical_architecture.md` | `0df8b440d7d10f05f525e68b88c39ac08fce738a` | `61c57979d1148f72151d2e2e8afb6b410832ff4d` |
| `docs/126_architecture_decision_handoff_numerics_and_metadata.md` | `0df8b440d7d10f05f525e68b88c39ac08fce738a` | `f515d3f1dbb13f7f588207edde307d4c481c8a08` |
| `docs/146_pe2_stage2_results.md`, `docs/148_pe2_stage2_review_submission.md` (new evidence for the W question: structural only) | the commit that carries this document | - |

For the ADR, from this stage: W = 56 is behaviour-preserving for single jobs of the existing engine and costs 8 flip-flops per cell; its accumulator feedback depth is an open timing question; nothing here bears on Architecture B's semantics, which were not implemented.

## 8. Budget accounting (each budget independent; nothing borrowed from Stage 1)

| budget | authorized | used | remaining (not carried anywhere) |
|---|---|---|---|
| Docker regression invocations | 3 | 3 (FAIL, FAIL, PASS) | 0 |
| Stage 2 simulation runs | 64 | 55 (52 preregistered + 3 development) | 9 |
| Stage 2 solver time | 14,400 s | 8,364.3 s (of which 8,262.8 s in the four miter checks; development 18.2 s) | 6,035.7 s |
| longest single check | 3,600 s limit | 3,600.1 s (a timeout; the runner ended the solver 0.1 s after the limit) | - |
| Stage 2 synthesis runs | 12 | 11 (10 planned + 1 repetition under contingency b) | 1 |
| Stage 1 budgets | - | not used | - |
| real-tensor R1 | as docs/141 | 0 | unchanged |

No design simulation, solver or synthesis run was made under the Docker allocation.

## 9. Decisions requested

1. Stage 2 disposition, given: simulation equivalence complete on 52 workloads; cell and converter formal results; whole-engine formal NOT ESTABLISHED (three timeouts); T-1 fired.
2. Whether the contingency k = 2 induction results satisfy the intent of H2-3 for the two cell statements, and whether the post-processed `control_cone` content may be re-established by a corrected, newly preregistered check.
3. How to evaluate the T-1 item (a timing-capable flow or library is not available in this repository).
4. Approval, by entry name, of the cleanup allowlist (A1 to A5), so that R1 can start.
5. Whether a separately versioned corrected docs/87 (272) should be issued.
6. CI: administrator action on billing; then the explicit run.
7. Still open from earlier reviews: the Stage 1 formal obligation; independent review of the OB-2 / OB-3 composition; the AC-70 amendment; OB-8 as a PE-2 integration entry gate.
