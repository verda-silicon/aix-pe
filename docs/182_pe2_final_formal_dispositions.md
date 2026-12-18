# 182. PE-2: final formal dispositions after the independent static review; AE-14; end of Stage 2 feasibility research; architecture direction

> Status: **DISPOSITION RECORD** written by the implementer under the owner's decision docs/180 (items 1 to 5), from the two review reports recorded verbatim in docs/181. Nothing was run: no solver, simulation, synthesis or numerical execution; no RTL, harness, tool, ledger, manifest or earlier result was modified. One obligation is CLOSED here under the owner's standing instruction (S1-F, section 2). **One disposition the owner made conditional on a successful review is NOT recorded, because the review found a configuration-scope defect (section 3). No repair is started.** All historical TIMEOUT and NOT ESTABLISHED records stand unchanged.

## 1. Erratum E-TW: the "candidate parameters" label of docs/171 and docs/176 is wrong in one parameter

Found by review B (docs/181 section 3, finding F-1); confirmed by the implementer against the sources. It is the implementer's error.

| | |
|---|---|
| what the documents say | docs/171 line 7: "the system uses 8-bit tags"; docs/171 and docs/176 (section 1 table, lines 16 and 28; sections 7, 8): the checks with NC 2, NCB 1, CARB 1, NBW 2, **TW 8** are "CANDIDATE parameters". `tools/pe2_fc.py` line 20 and `tools/pe2_fr.py` line 29 carry the same value |
| what the candidate configuration is | **TW = 10**: `spec/pe1_5/candidate_configuration.yaml` line 98; `tools/gen_params.py` line 104; `rtl/matrix_subsystem_top.sv` lines 31 and 473 (`mx_stream #(... .TW(TW) ...)`). TW = 8 is the DEFAULT of `mx_stream`, not the candidate's value |
| every other engine parameter | matches the candidate: NC 2, NCB 1, CARB 1, NBW = BWR = 2, AW = KMAX, NAW 1, SW 1, PART 1, RW / CW / KW 7 / 7 / 8 (review B, by reading) |
| corrected label, to be read wherever those documents say "candidate parameters" | **"the candidate configuration's engine parameters except the tag width: NC 2, NCB 1, CARB 1, NBW 2 with TW = 8 (candidate: TW = 10)"** |
| records affected (they are on record at TW = 8 only, at every size) | P1 control identity and refinement (`idnc_*`, `ref_*`); P4 interconnect and read-out (`xc2_*`); the Stage 1 assertion results at these parameters (`s1c_*`; `env_c*`, `samp_c*`, `eq_*_c*`, `fwd_*_c*`) |
| records NOT affected | the 64 x 64 job-length invariant (`jd_*`): in its base model the tag inputs feed no cell and no tag register survives, so it does not depend on TW (review B, verified on the built model). The module-level proofs: cell (`cell_*`, `cellrst_*`, `cellctl_*`), converter (`conv_*`). Everything at the ORIGINAL Stage 1 configuration (TW = 4, the harness's own parameter, correctly labelled) |
| plausibility of a difference at TW = 10 | in `mx_stream.v` TW sizes only `tag0`, `tag1`, `ptag`, `stag`, `out_tag`, `out1_tag`; a behavioural difference is implausible. **That is a reading, not a result. TW = 10 is an unvalidated configuration.** Nothing is inferred for it |
| what is done about it | this erratum; dated pointer lines appended to docs/171 and docs/176; the register (docs/101 section 14). The tools and the recorded results are NOT edited (their hashes are in the manifests). **No check is rerun and none is proposed for automatic execution** (owner: no repair campaign, no solver execution) |
| downstream readers | `aix-arch` docs/94 (at `7e686a5a`) records "candidate-parameter formal results" from docs/171; that record inherits the label. `aix-arch` is read-only here and is not modified; the correction is reported in docs/186 for the architecture owner |

## 2. Stage 1 formal obligation (S1-F): CLOSED

**Basis.** Owner, docs/180 item 1: "If the independent review finds no material defect and confirms the original acceptance scope is covered, close the Stage 1 formal obligation without requesting another approval." Review A's overall conclusion, verbatim: "NO MATERIAL DEFECT FOUND; original Stage 1 acceptance scope covered." Erratum E-TW does not touch the original acceptance scope: the original harness's configuration is 4 x 4, KMAX 4, default parameters with its own TW = 4, checked at exactly that configuration (`*_d4x4k4`, `s1inv_*`, `refd_4x4k4`).

**Disposition: S1-F CLOSED — ESTABLISHED BY COMPOSITION (machine-checked parts joined by a written argument; independently reviewed, read-only).**

| | |
|---|---|
| statement closed | the sixteen Stage 1 interface assertions of `formal/pe2_s1/mxs_fv.sv` hold in all reachable states of `mx_stream` in isolation at the ORIGINAL configuration (4 x 4, KMAX 4, NC 2, default NCB / CARB / NBW, TW 4), with first-cycle and with free reset, under the Stage 1 environment assumptions |
| how | induction (k = 2, AM-1) of the restated set on the control abstraction (`s1inv_*`, docs/163); environment, assumption and sampling identity (`env_d4x4k4`, `samp_d4x4k4`, negative control `envneg_4x4k4`); guards and conditions equal (`eq_*_d4x4k4`); the original sixteen derived from the restated set (`fwd_*_d4x4k4`, `fwd_*_rst_d4x4k4`) with covers and canaries; control refinement to the concrete engine (`refd_4x4k4`). docs/176 sections 2 and 8.1, 8.2 |
| NOT how | not by the preregistered bounded checks. **`f1_bmc`, `f4_reset_bmc`, `f6_induction` and `s1abs_bmc_d20` remain TIMEOUT; `ghost_4x4k4` remains NOT ESTABLISHED.** HF-1 as preregistered ("f1 and f4 hold to their depths" by those checks) was not met by those checks and is not relabelled as met by them |
| additional evidence, not part of the closed scope | the same correspondence and the sixteen by induction with NC 2, NCB 1, CARB 1, NBW 2, **TW 8** at 4 x 4, 8 x 8, 16 x 16 and 64 x 64 / KMAX 128 (`s1c_*`, `*_c*`). Not the candidate configuration (E-TW). No nonvacuity check of CORR-FWD at these sizes (review A F2) |
| conditions that carry forward | the legal-shape assumption at `start` (1 <= k <= KMAX and the m and n ranges: IO-K, OPEN); `mx_stream` in isolation (no feeder, L1 or command stage); nothing about numerics; clock-aligned reset model; trust in Yosys, the SMT back end, z3 and the structural signature tool |

**Review A's findings, kept with the closure** (none classed material by the reviewer; none repaired; each is a limitation of the evidence, recorded so that a later reader does not have to rediscover it):

| finding | consequence recorded |
|---|---|
| F1 several solved models were built before the preregistration commit and reused from cache; manifests do not hash the model file | disclosed in docs/176 status note; the reviewer verified sources, edits and name lists after the fact. Build-time tool version unrecorded. Infrastructure improvement for any later campaign: key caches on source hashes; hash the model into the manifest |
| F2 no nonvacuity evidence for CORR-FWD outside `d4x4k4` | as preregistered; the closed scope (`d4x4k4`) has it |
| F3 the cover `c_rst_midjob` reached at step 2 cannot witness a reset interrupting an ACCEPTED job (it needs at least four cycles) | **the reading "a reset in mid job" in docs/133 section 4.1 and "the reset hitting a busy engine" in docs/176 is too strong and is withdrawn here.** The cover was reached as written; what it shows is weaker than described. HF-2 ("every cover reached") stays met as preregistered; the free-reset INDUCTION does not depend on it. This weakness predates this activity (Stage 1) |
| F4 the structural signature ignores register initial values | by reading there is no difference (`init` = 1 in all three tops; no initialised register in the engine). A blind spot of the tool, recorded |
| F5 the free-reset base case of the restated set is not a ledger record | closed by a short argument the reviewer gives (cycle 0 is the forced reset; every restated property is guarded by `rst_n`); that argument was missing from docs/176 and is adopted here |
| F6 ENV compares two models and CORR-FWD runs on a third; F7 included files are not in the manifests; F12 the refinement is proved under a more general top | joins by construction or by git history, verified by the reviewer; not checks |
| F8 to F11, F13, F14 | notes. F13: the sentence "every result has covers or a canary" in docs/179 section 5 is not literally true (candidate-size FWD and the 64 x 64 job-length checks have none at their own size, as preregistered); corrected here |

**Independence, stated plainly.** The reviewers are separate agent instances that authored nothing under review and received only a written brief; they are of the same model family as the author. If the owner requires a human or differently sourced review for this closure, S1-F should be read as closed subject to that, and the owner's instruction to reopen is all it takes; nothing downstream has been built on the closure.

## 3. Compositional equivalence W = 48 / W = 56 (AE-4): the 64 x 64 extension is NOT recorded; the affected statement stays open for the owner

**What the owner authorized (docs/180 item 2):** subject to successful review, record "CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4, 16x16 AND 64x64 UNDER STATED ASSUMPTIONS AND VALIDATED DOMAINS."

**What the review found (review B, verbatim conclusion):** "NO MATERIAL DEFECT FOUND in the job-length composition; but the 64x64 compositional statement is NOT fully supported", because premises P1 and P4 are on record only at TW = 8 (E-TW). The reviewer classes this MATERIAL as to configuration scope, not as to proof soundness.

**Disposition by the implementer: the review was not unconditionally successful, so the owner's wording is NOT entered in the register.** The owner's rule for a material finding applies: reported, the affected obligation retained as open, no repair initiated.

| part | standing |
|---|---|
| the controller-to-row composition of the 64 x 64 job-length invariant | **REVIEWED, NO DEFECT.** Exact partition confirmed by an independent recomputation (12,420 = 132 + 64 x 192; every assertion in exactly one group); in every row model the assumptions are the three environment assumptions plus exactly G0's 132, the goals exactly that row's 192, the intersection empty, no other row present; G0 proved with no row assumption; dependency graph environment -> G0 -> rows, acyclic; free reset adequate; no cutpoint or abstraction boundary added. The owner's acceptance of the invariant under its stated assumptions (docs/180 item 2) stands, and it does not depend on TW |
| premise coverage at 64 x 64 | every premise P1 to P5 has a record at 64 x 64 of the same kind as at 4 x 4 and 16 x 16 (review B item 6 table). None rests on default-parameter records or on a smaller size |
| the configuration those records are at | NC 2, NCB 1, CARB 1, NBW 2, **TW 8**; square sizes 4 x 4 (KMAX 4), 16 x 16 and 64 x 64 (KMAX 128); W in {48, 56}; S = 24. **Not the candidate configuration (TW = 10)** |
| the owner's existing disposition "ESTABLISHED AT 4x4 AND 16x16 UNDER STATED ASSUMPTIONS" (docs/175) | unchanged; it is the owner's. **It was made on documents carrying the wrong label, and the same TW gap exists at 4 x 4 and 16 x 16.** Whether it stands as worded is put to the owner with the 64 x 64 question |
| "whole-engine equivalence at 64 x 64" | unchanged: NOT ESTABLISHED as a disposition; the monolithic records (`jlc_ind_64x64k128`, the three miters) remain TIMEOUT and are not rerun |

**What "stated assumptions and validated domains" must contain if the statement is recorded** (from review B item 6; adopted): the full shape contract at `start` (1 <= k <= KMAX, and the m and n ranges; IO-K, open); registered `out_ready`; the engine in isolation; clock-aligned reset; NC 2, NCB 1, CARB 1, NBW 2, PART 1, AW = KMAX, NAW 1, **TW 8**; the three sizes; W in {48, 56}, S = 24, at most 128 terms per job per cell; the converter only DIFFERENTIALLY and only on sign-extended 48-bit inputs (docs/151; AE-1 open); P1 and P4 as STRUCTURAL checks; the final step from P1 to P5 to equal result words as a WRITTEN argument, machine-checked at no size; non-interference of the job-length instrumentation machine-checked at 4 x 4 default parameters only; no cover or canary at 64 x 64 (satisfiability of the assumption set there by argument and by local logs, not by a ledger record).

**Decision requested of the owner (three ways; none is taken here):**

| option | content | cost |
|---|---|---|
| (i) record the statement with the validated domain written out, TW = 8 named | the owner's wording already says "VALIDATED DOMAINS"; the domain would be the list above. It would then be a statement about a configuration that differs from the candidate in tag width | none; documentation |
| (ii) authorize a bounded re-establishment of the TW-dependent records at TW = 10, under new names | P1 and P4 are structural (no solver); the Stage 1 assertion checks at these sizes took a few solver-seconds each in the recorded runs. An estimate from those records, not a promise | needs an authorization and a preregistration; none exists (docs/180 item 4: no budget) |
| (iii) leave the 64 x 64 extension unrecorded | AE-4 keeps its current standing | none |

The implementer's recommendation is (i) now, because it is exactly what the evidence supports, and (ii) with the first formal budget that is released for any purpose, because the candidate configuration is what later stages will instantiate.

**Not generalized, in any option:** unvalidated configurations (TW = 10 included); full-range W = 56 converter correctness (AE-1); Architecture B persistent accumulation; W = 64 / S = 32.

## 4. AE-14

| | disposition (owner, docs/180 item 3; consistent with `aix-arch` docs/95 at `b8954259`) |
|---|---|
| **AE-14-S validated software-agreement component** | **CLOSED.** Content: the R1 agreement of pe2-n1.0 with reference 2.0 on all 96 configurations (1,499,136 comparisons, binary32 and BF16); the directed regression of pe2-n2.0 (6,265 result elements identical; outcome names equal; no result where the reference has none; the single-block signed zero against an independent oracle; the four invalid product outcomes) |
| **AE-14 overall** | **PARTIAL** |
| explicit limitations (preserved, not closed) | (1) `INVALID_REF_FORMAT` by a reference vector of the WRONG LENGTH: implemented in pe2-n2.0, never exercised. (2) the reference's `ABORTED` outcome: not represented as a separate outcome in pe2-n2.0, never compared. (3) pe2-n2.0 over R1: EXECUTED on 10 of 96 configurations (2 of 16 sites) |
| executed evidence against construction-based argument | **EXECUTED:** everything in AE-14-S above, and the 10 recomputed R1 configurations. **BY CONSTRUCTION ONLY, not executed:** agreement of pe2-n2.0 with the stored R1 results on the other 86 configurations (pe2-n2.0 calls pe2-n1.0's arithmetic for valid multi-block products). A construction argument is not cited as an execution anywhere |
| carried into implementation verification | (1) wrong-length reference vector: Stage 3 acceptance (the consumer's format check; docs/183 PA-R3, PA-R7). (2) ABORTED: Stage 4 acceptance (a block offered after an invalidation; an issuer abort; docs/183 PA-R10, PA-O4). (3) pe2-n2.0 on real-tensor products: only if the Stage 5 suite includes them, under its own authorization. docs/185 section 2.3 |
| not authorized, not done | any numerical experiment, R1 rerun, activation capture or model download |

## 5. End of Stage 2 feasibility research

| | (owner, docs/180 item 4) |
|---|---|
| Stage 2 feasibility research | **COMPLETE** |
| Stage 2 | **conditionally accepted; NOT an unconditional PASS** |
| budgets | no additional formal, numerical, timing, synthesis or width-feasibility budget is released. **Unused budgets EXPIRE:** 2,546.2 solver-seconds of the final formal residue (docs/176), and every earlier remainder. Nothing is carried anywhere |
| remains OPEN | T-1 target-technology feasibility; AC-76; IO-K implementation and verification; AE-1; AE-4 as in section 3; AE-5 product level; every other row of docs/185 section 2 |

Final accounting of the Stage 2 line of work, for the record (no new execution since `fe85565`): final formal residue 193 checks, 1,053.8 of 3,600 solver-seconds, no timeout (docs/176); the earlier activities as their own documents state. This submission: 0 solver-seconds, 0 simulation runs, 0 synthesis runs, 0 numerical executions.

## 6. Architecture direction

| | (owner, docs/180 item 5) |
|---|---|
| PE-2 architecture DESIGN DIRECTION | **B56/S24** (product-wide accumulation, W = 56, S = 24): SELECTED |
| numerical reserve | B64/S32: RETAINED; not implemented; S is a literal in `mx_cell`; neither feasibility route of docs/166 section 2 is authorized |
| normative architecture | **Architecture A** (unchanged) |
| production default | **W = 48** (unchanged; no default of any RTL or configuration is changed) |
| what the selection is not | not normative adoption of Architecture B; not authorization for Stage 3 RTL implementation. In `aix-arch` at `b8954259` gate G-2 is NOT MET and G-6 is OPEN |
| what it is used for | the contract design of docs/183 (clauses marked [B]), the memory-ownership assessment docs/184, and the entry-gate matrix docs/185 |

## 7. Status of the formal obligations after this record

| obligation | status |
|---|---|
| **S1-F** | **CLOSED** (section 2), established by composition, independently reviewed read-only; original TIMEOUT records preserved |
| **AE-4** | OPEN. Conditional compositional equivalence at 4 x 4 and 16 x 16 (owner, docs/175) with erratum E-TW; job-length invariant at 64 x 64 accepted (owner) and its composition reviewed without defect; **the 4 x 4 / 16 x 16 / 64 x 64 statement NOT recorded, pending the owner's decision on E-TW**; whole-engine equivalence NOT ESTABLISHED |
| **IO-K** | OPEN (implementation, verification); requirement in docs/183 section 1. Every engine proof assumes the legal shape |
| **AE-1** | OPEN, NOT STARTED (Stage 5); requirement text docs/183 section 9 |
| **AE-14** | PARTIAL; AE-14-S CLOSED |
| AE-5, AE-6 / T-1, AC-76 and all others | unchanged (docs/101 section 14; docs/185) |

> **Dated pointer, 2026-12-17 (appended; nothing above is changed).** Sections 3 and 7 are superseded where they say the compositional statement is not recorded: the owner accepted option (i) (docs/187 item 2); the recorded disposition, with the TW = 8 restriction, is in docs/188 section 2.
