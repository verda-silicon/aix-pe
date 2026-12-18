# 181. PE-2: independent read-only static review of the final formal residue (the two reviewers' reports, verbatim)

> Status: **REVIEW RECORD** (owner, docs/180 items 1 and 2). Two reviews were made, each by a separate reviewer agent started with no knowledge of this session: a fresh instance that received only a written brief (the repository path, the hard rules, the review scope as the owner listed it, and a report format) and read the artifacts itself. **Neither reviewer wrote the observer (`formal/pe2_fr/sc_couple.sv`), the wiring tool (`tools/pe2_fr.py`) or any document under review; both are instances of the same model family as their author, which is the limit of the independence available in this session and is stated here so that the owner can require a human or differently sourced review if that is not sufficient.** The briefs asked for defects, not confirmation, and offered three fixed conclusion wordings. Both reviews were strictly read-only: no file written, no yosys, solver, simulator, synthesis, pytest, make or `tools/` program run; existing ledgers, manifests and already-built artifacts under `build/` were read. Sections 2 and 3 are the reports exactly as returned (only heading levels shifted). The implementer's reading and the dispositions that follow from them are in docs/182, not here. HEAD during the reviews was `7a46792` (docs/180 only, after `fe85565`); the untracked draft the reviewers mention is docs/183 of this submission.

## 1. Summary of the two conclusions (the reports govern)

| review | scope (docs/180) | reviewer's overall conclusion, verbatim |
|---|---|---|
| A | item 1: Stage 1 assertion correspondence (observer, tool, assertion / guard / signal / assumption correspondence, reset and sampling, ghost state, the three-part argument, nonvacuity, original acceptance scope) | "NO MATERIAL DEFECT FOUND; original Stage 1 acceptance scope covered" (14 findings: 7 MINOR, 7 NOTE) |
| B | item 2: controller-to-row composition of the 64 x 64 job-length invariant (partition, assumption dependencies, circularity, reset, coverage of the original equivalence properties) | "NO MATERIAL DEFECT FOUND in the job-length composition; but the 64x64 compositional statement is NOT fully supported": the records labelled "candidate parameters" ran at tag width TW = 8, the candidate configuration's engine instance has TW = 10 (finding F-1, classed MATERIAL as to configuration scope, not proof soundness; 12 findings in all) |

Finding B F-1 was checked by the implementer against the sources before this record was written and is CONFIRMED: `spec/pe1_5/candidate_configuration.yaml` line 98 (`TW: '10'`), `tools/gen_params.py` line 104, `rtl/matrix_subsystem_top.sv` lines 31 and 473; `tools/pe2_fc.py` line 20 and `tools/pe2_fr.py` line 29 use TW = 8, which is the default of `mx_stream` and not the candidate's value. The label is the implementer's error, first made in docs/171.

## 2. Review A: Stage 1 assertion correspondence (verbatim)

### Independent static review: PE-2 final formal residue (docs/176), Stage 1 assertion correspondence

#### (a) Scope and method

**Read in full:** `formal/pe2_fr/sc_couple.sv`, `formal/pe2_s1/mxs_fv.sv`, `formal/pe2_pd/mx_stream_inst.vh`, `pd_top.sv`, `fc_top.sv`, `stubs.sv`, `cell_ctl.vh`, `ctl_top_c.sv`, `tools/pe2_fr.py`, `tools/vinfra.py`, `tools/pe2_fc_struct.py`, `tests/unit/test_pe2_fr.py`, `formal/solver.py`, docs/176, docs/179, docs/137.

**Read in part:** docs/132 (sections 1 to 6 and additions), docs/133 (formal section), docs/163 (S1 rows), `tools/pe2_pd.py` (`instrumented`, `CTRL`), `tools/pe2_fc.py` (`js`), the parameter header of the pinned `mx_stream.v`.

**Parsed with read-only python:** the ledgers of `pe2_fr`, `pe2_pd`, `pe2_fc`, `pe2_s1`; `results/pe2_fr/plan.json`; a sample of manifests from all four stages.

**Pre-existing build artifacts read, nothing regenerated:**
- `build/pe2_fr/corrbase/*/base.il` and `base.ys`
- `build/pe2_fr/models/corr_*/{patched.il, model.ys, assert.txt, assume.txt, cover.txt, smtbmc_*.log}`
- file modification times under `build/pe2_fr`
- a line diff of `base.il` against `patched.il` for three models (d4x4k4 fwd, d4x4k4 eq, c64x64k128 fwd)

**Git, read-only:** `log`, `diff`, `show --stat`, `status`; `shasum` of sources.

Nothing was written, and no yosys, solver, simulator, pytest or `tools/` script was run.

**Repository state differs from the brief.** HEAD is `7a46792` (docs/180, the owner's decision record, 19:56:49), one commit after `fe85565`. It adds only that one document. There is also an untracked `docs/183_pe2_unified_contract_amendment_proposed.md`. Everything reviewed is identical at `fe85565` and HEAD.

**Could not check statically:**
- What Yosys 0.71 `cutpoint`, `chparam` on a not-yet-derived module, `memory_map`, `async2sync` and `chformal -lower` actually do. I rely on recorded widths, covers and logs as indirect evidence.
- Whether any solver result reproduces.
- Soundness of `pe2_fc_struct.Net` beyond reading it; its unit tests were not run.
- Which version of `tools/pe2_fr.py` built the models that were cached before the preregistration commit.
- Whether the signature comparison was evaluated on `build/pe2_fr/dev/env/{h,t}.json` (17:58) before preregistration. The files exist; nothing shows a comparison either way.
- The job-length decomposition was read only for circularity and accounting, not reviewed in depth.

#### (b) Findings

| ID | Item | Severity | Finding and evidence |
|---|---|---|---|
| F1 | 2, 9 | MINOR | **Several solved models were built before the preregistration commit and reused from cache; manifests do not bind the model file.** `build()` returns a cached model whenever `built.json` exists (`tools/pe2_fr.py:318-320`); `corr_base` does the same on its `ok` file (`:102`). `model.smt2` of `corr_d4x4k4_eq_S1_RST_FREE_SC_EQ` and `corr_d4x4k4_fwd_SC_FWD` is dated 18:01:19; `jd_4x4k4_*` 17:56; `jd_64x64k128_g0`, `row5`, `row40` 18:00:51 to 18:00:54. The preregistration commit `e991533` is 18:02:29 and the solver runs on these models are 18:14 to 18:30. Their manifests record the tool hash at solve time (`aaf03cb1`, the FR-A1 version), not the tool that built the model, and no manifest hashes `model.smt2` or `patched.il`. Mitigation I verified: `sc_couple.sv` is dated 18:01:18, one second before the models, and its hash `6b2c8949` is the committed one; harness, instrumentation and stubs are older and unchanged; the `base.il` to `patched.il` diffs show exactly the intended edits; `assert.txt` and `assume.txt` of all 17 `corr_*` models have the intended names. Residual: the build-time tool version is unrecorded. Repair: hash the model file into the manifest or invalidate the cache on source hash. |
| F2 | 7 | MINOR | **CORR-FWD has no non-vacuity evidence at any candidate configuration.** `fwd_cover_*`, `fwd_rst_cover_*` and `fwd_canary_*` exist at `d4x4k4` only (`tools/pe2_fr.py:284-286`). `V.smtbmc` runs `yosys-smtbmc` without `--presat` (`tools/vinfra.py:143`), and the logs show only "Checking assertions in step N". A candidate `fwd_base_*` or `fwd_ind_*` would therefore pass vacuously if the 39 assumptions were inconsistent in that model. Consistency there rests on the argument (`s1c_*` plus `env_c*` plus same sources), not on a check. `fwd_base_c64x64k128` runs to depth 3 in 0.6 s. This was preregistered (docs/176 section 6 asks for covers and canaries at `d4x4k4` only), so it is not a deviation. The `d4x4k4` closure is unaffected. Repair: one cover or canary run on a candidate FWD model. |
| F3 | 7, 8 | MINOR | **`c_rst_midjob` reached at step 2 cannot witness a reset interrupting an accepted job.** The cover is `!live && $past(busy[0], 2)` (`mxs_fv.sv:84`). Cycle 0 is the forced reset, so at step 2 the `$past(...,2)` term refers to cycle 0 or earlier (pre-reset or uninitialised history). A real accept, busy, reset, release sequence needs at least four cycles. docs/176 line 170 calls it "the reset hitting a busy engine at step 2", and section 8.2 lists `f5_reset_cover` as "already met". The weakness is inherited: `cf4_reset_cover_d10` also reports step 2, and docs/133 section 4.1 reads it as "a reset in mid job". This is by reasoning; I could not inspect a trace. It does not affect the induction with free reset; it weakens the free-reset non-vacuity evidence and the HF-2 reading. Repair: state that this cover does not demonstrate a mid-job reset. |
| F4 | 2, 4 | MINOR | **The structural signature ignores register initial values.** `Net.leaf`, `signature` and `close` hash cell type, parameters and input signatures (`tools/pe2_fc_struct.py:79, 111, 151`). In Yosys JSON the initial value is a wire attribute, which is never read. ENV would therefore report "identical" for two tops whose `init` flag started differently, and `a_reset` depends on exactly that flag. `envneg` does not exercise this. By reading there is no actual difference: `reg init = 1'b1` at `mxs_fv.sv:43`, `pd_top.sv:22`, `fc_top.sv:24`; `attribute \init 1'1` on `\init` in the three `base.il` files I checked; no initialised `reg` in the pinned `mx_stream.v`. The same applies to `refd_4x4k4`. Repair: include the init attribute in the state signature. |
| F5 | 6 | MINOR | **The base case of the restated set under free reset is not a ledger record.** `fwd_*_rst_*` assume the 36 restated properties with reset free. Their cited provenance (docs/176 section 2.2 and 8.2 row `f4`) is `s1inv_ind_rst_a1` and `s1c_ind_rst_*`, which are induction steps. The only base cases, `s1inv_base_a1` and `s1c_base_*`, were run with defines `['PD_S1']`, i.e. first-cycle reset. The gap closes by a short argument: at k = 2 only cycles 0 and 1 matter, cycle 0 is the forced reset, and every restated property is guarded by `rst_n`, so the free-reset prefix is either disabled or a first-cycle-reset prefix. That argument is not written in docs/176. Separately, `s1abs_rst_bmc_d16` (unmodified harness, free reset, 16 cycles, on the abstraction) is ESTABLISHED and supports `f4`'s own depth. Repair: write the argument into the composition or record a free-reset base. |
| F6 | 6 | MINOR | **ENV compares two models; CORR-FWD runs on a third.** ENV's model H is `mxs_fv` around the pinned engine and model T is `pd_top`/`fc_top` around the instrumented copy (`tools/pe2_fr.py:226`). CORR-FWD's model is `mxs_fv` around the instrumented copy (`:103`). That its engine and its 36 restated cells are those of T is by construction (same files, same `chparam` lines), not by a check. Indirect evidence I found: in `corrbase/c4x4k4/base.il` and `c64x64k128/base.il`, `dut.wb_valid` is 4 bits and `dut.tag0` 8 bits, so NBW and TW took effect. CARB is set by the same `chparam` command but is not observed directly in the combined model. docs/176 section 2 line 49 says "ENV checks that this produced the candidate engine", which is true for H only. Repair: run the signature comparison on the combined model too. |
| F7 | 6 | MINOR | **Included files are not hashed in manifests.** `formal/pe2_pd/cell_ctl.vh` (the body of the cell stub) is in no manifest of any stage. `formal/pe2_pd/mx_stream_inst.vh` is absent from the `s1inv_*` and `s1c_*` manifests; they list only `build/pe2_pd/src/mx_stream.v` (which carries just the include line), the top and `stubs.sv`. docs/163 line 50 says the file's sha256 is in the attempt's manifest; for `formal__s1inv_base_a1.json` it is not. That the properties proved by `s1inv_*`/`s1c_*` are the ones assumed here therefore rests on git history. I checked it: the file last changed in `ee9ec62` (11:39:20), before `s1inv_base_a1` (12:23:49), and not since; `cell_ctl.vh` is unchanged since `a0e91f5`. The other shared sources match across manifests: instrumented copy `d6650e45`, stubs `caa13b4a`, `pd_top` `a9b0b522`, `fc_top` `95e2ff14`, harness `405d9ed4` and pinned engine `89c2bc9e` (both equal to `f1_bmc`'s manifest), same yosys and z3. Repair: add included files to `sources()`. |
| F8 | 2 | NOTE | `audit()` checks assertions and covers by count only, and checks converted assumptions against the tool's own list (`tools/pe2_fr.py:331-340`). A wrong `rule` with a matching count would pass. I checked by name for all 17 `corr_*` models: every FWD model has exactly the 16 harness labels plus 8 observer assertions as goals (plus `p_canary` in the canary model), and 16 `dut.g_*` plus 20 invariants plus 3 environment assumptions; every EQ model has 39 observer assertions and 3 environment assumptions. No cell is both goal and assumption; no goal set is empty. |
| F9 | 7 | NOTE | `envneg_4x4k4` changes NBW and CARB together. The ledger shows both were detected (`in:wb_valid`, `wb_ctx`, `wb_first`, `wb_k`, `wb_data`, and `dut.rr`). It does not exercise a difference in an assumption cell, an input driver or an initial value. |
| F10 | 1 | NOTE | `seen_done` / `pd_seen_done` are not coupled. Only the harness cover `c_mode_back` reads `seen_done`; no assertion does. All coupling and equality assertions except `k_mem` are under `if (!init)` (`sc_couple.sv:39`). Equality in cycle 0 follows from `a_reset` forcing `rst_n = 0`, not from an assertion. docs/176 says "every cycle after the first", which is accurate. |
| F11 | 2 | NOTE | The claim that the cut in CORR-EQ frees the engine outputs for both sides with one shared value depends on `cutpoint` handling net aliases after flattening. I could not verify this in Yosys. The recorded evidence is consistent with it: all 16 `cv_*` covers reached, including `cv_onehot`, which is unreachable on the real engine, while every `e_a_*` holds. |
| F12 | 8 | NOTE | The step to the concrete engine (`refd_4x4k4`) is made under `ctl_top_c` (free `out_ready`, free write ports), not under the harness. That is more general, and applying it under the harness is an argument. `refd` reports 74 state elements and ENV 76 (plus `out_ready` and `init`), so the cell stubs lie outside the control closure, and `cellctl_*`, cited in 8.2, is not needed for the sixteen. |
| F13 | 9 | NOTE | docs/179 section 5 says "every result has covers or a canary". That is not literally true: candidate FWD (F2) and the 64 x 64 job-length checks have none at their own size, as preregistered. docs/176 line 170 "at the same steps as in Stage 1" refers to the contingency covers `cf3`/`cf4`; the steps of `f2`/`f5` were never kept. |
| F14 | - | NOTE | HEAD is `7a46792`, not `fe85565`; an owner's decision (docs/180) on this submission is already committed. I did not read it. |

#### (c) Verdict per item

**1. `sc_couple.sv`: as documented, no defect.**
- No `assume` anywhere in the observer; everything it adds is a proof goal, so an error in it can only make a check fail.
- Port packing matches the tool's wiring (`{[1],[0]}` for the four pairs, entry 7 to 0 for the queues); `seen`, `srp`, `occ` index correctly.
- Assertion counts match: 39 with `SC_EQ`, 8 with `SC_FWD`, 24 covers.
- The queue-reading conditions are compared only when the entry was written or the read is irrelevant, exactly as docs/176 states. CORR-FWD does not depend on that weakening: it asserts the harness's own `g_tag`/`g_last` directly, with `k_mem` and `i_occ` as proved lemmas.
- `k_mem` is not guarded by `init` and has no reset, consistent with the queues.
- No assertion is vacuous: `cv_*`, `cm_*` and `p_canary` were reached or found.

**2. `tools/pe2_fr.py`: builds what docs/176 says.**
- Diff of the patched text against the base: FWD changes exactly 36 `FLAVOR` lines, removes the copy's 3 cover cells and inserts one cell. EQ removes exactly 61 `$check` cells (16 + 36 + 6 + 3) and inserts one cell.
- No circularity; no empty goal set; `cutpoint` appears only in EQ models.
- `memory_map` is restricted to the four ghost queues.
- Budget and ledger accounting are honest.
- Weaknesses: F1 (cache), F8 (audit by count), F4 (signature blind to initial values), F11 (cutpoint not verifiable statically).

**3. Sixteen pairs: conditions are textually identical modulo the `pd_` prefix.**
- Guard differences are exactly the three in docs/176 section 2:
  - `!init && rst_n` against `rst_n` (13 labels);
  - `live` against `pd_live` (`g_done0/1`, `g_mode`);
  - `!live` against `$past(!rst_n)` (`g_reset`).
- In each the restated guard is equal or weaker, so the restated property is equal or stronger. They coincide only under `a_reset` (`rst_n = 0` while `init`).
- The difference is covered by machine checks: `e_en_*` under the harness's free-reset assumption in `eq_base_*`/`eq_ind_*`, and directly by CORR-FWD.
- The three assumptions are textually identical in `mxs_fv.sv:48-54`, `pd_top.sv:25-31`, `fc_top.sv:27-33`, and compared by ENV.
- In the patched model the harness's 13 unconditional labels share one enable net, the three `live` labels another, and `g_reset` its own, as the source implies.

**4. Reset, initialization, sampling: no defect found.**
- Base cases start from the harness's real initial state.
- Induction at k = 2: the logs show success at "step 0", i.e. two assumed prior states. Base depths are 3 to 10, sufficient.
- `init` can be 1 only in the first state of an induction window, where reset is forced, so the `!init` guard cannot be used to escape.
- `$past` registers of the two sides are separate but pinned by the k = 2 window.
- No `$initstate` is used.
- SAMP records the same trigger for all 32 cells.
- Residuals: F4, F5.

**5. Ghost correspondence: proved, never assumed.**
- `k_cnt`, `k_wp`, `k_rp`, `k_rc`, `k_live`, `k_seenf`, `k_mem` (and `i_occ` in FWD) are assertions in every model that uses them.
- They are established by base and induction: with the engine outputs cut free in EQ, and jointly with the sixteen in FWD.
- `seen_done` is uncoupled and irrelevant (F10).

**6. Three-part argument: sound and acyclic, with four joins that are argument, not record.**
- Order of dependence: the restated set is proved without the harness; the harness's sixteen are proved from it; the coupling is proved jointly with the sixteen.
- Each part has named records: `s1inv_*`/`s1c_*`, `env_*`, `fwd_*`.
- Unrecorded joins:
  - the free-reset base of the restated set (F5);
  - identity of the combined model with T (F6);
  - identity of the restated text across activities, held by git history rather than manifests (F7);
  - transfer of `refd` from `ctl_top_c` to the harness (F12).
- Parameters agree across parts:
  - `s1inv_*`: R, C, KMAX = 4, RW, CW, KW = 3, TW = 4, defaults otherwise, which is `d4x4k4`;
  - `s1c_*_64x64k128`: CARB 1, NBW 2, NC 2, NCB 1, TW 8, RW 7, CW 7, KW 8, which is `c64x64k128`.
- I found no join that is actually false.

**7. Non-vacuity: adequate at `d4x4k4`, thin elsewhere.**
- EQ: 24 covers at `d4x4k4` and `c4x4k4`; canary at `d4x4k4`.
- FWD: the harness's 5 and 6 covers and its own canary at `d4x4k4`.
- ENV: negative control found.
- Without evidence: FWD at every candidate configuration (F2).
- Without a dedicated canary: the coupling assertions and SAMP.
- `c_rst_midjob` does not show what it is said to show (F3).

**8. Original acceptance scope: covered at the original configuration, compositionally.**
- `f1` and `f4` (HF-1): implied at every depth at 4 x 4, KMAX 4, CARB 0, NBW 1, TW 4, by `s1inv_*`, `env_d4x4k4`, `fwd_*_d4x4k4` and `refd_4x4k4`. `f4`'s 16 cycles are also supported directly on the abstraction by `s1abs_rst_bmc_d16`.
- `f2`, `f3`, `f5` (HF-2): met in Stage 1 on the concrete engine, subject to F3 for one cover.
- `f6`: reported as preregistered.
- Nothing is silently dropped. The re-scoping (control abstraction plus structural refinement instead of a bounded run on the real cells) is stated openly in 8.2 and in the proposed wording.
- Historical records are intact: `f1_bmc`, `f4_reset_bmc`, `f6_induction`, `s1abs_bmc_d20` remain TIMEOUT in their ledgers, and no file under `results/pe2_s1`, `pe2_pd`, `pe2_fc` changed in `e85d3d4..fe85565`.

**9. Ledger: consistent with docs/176 and docs/179.**
- 386 lines: 193 planned and 193 results. 179 solver checks (88 bounded, 85 induction, 6 cover) and 14 structural.
- 189 ESTABLISHED, 4 canaries found; no TIMEOUT, ERROR, AUDIT FAILED or incomplete record.
- Cost sum 1,053.8 s; maximum 19.0 s (`jd_row28_ind_64x64k128`).
- Row inductions 11.4 to 19.0 s, sum 948.8 s; row bases sum 63.3 s.
- No name planned twice; plan and ledger name sets are identical; elaborated counts equal expectations for every solver check.
- Ordering:
  - preregistration commit 18:02:29, first check 18:02:36;
  - FR-A1 commit 18:14:10, `envneg` 18:14:12, first solver check 18:14:20;
  - FR-A2 commit 18:37:24, `refd` 18:37:26.
- Manifests show repository revisions `e991533`, `37b95b6`, `c53824b` with no dirty paths.
- Sections 1 to 7 of docs/176 have no deleted line since `e991533`.
- Tool diffs for FR-A1 and FR-A2 are confined to what the amendments state.

#### (d) Overall conclusion

NO MATERIAL DEFECT FOUND; original Stage 1 acceptance scope covered

#### (e) Limitations of this static review

- No tool was run. Every statement about Yosys or smtbmc behaviour is from reading scripts, logs and artifacts, not from observing the tools.
- The conclusion at `d4x4k4` depends on `pe2_fc_struct` signatures being a sound equality check. I read the code and found one blind spot (F4), but did not test it.
- F3 is by reasoning about cycle counts, not from a trace.
- The earlier proofs (`s1inv_*`, `s1c_*`, `ref_*`, `inst3`, `cellctl_*`) were taken from their ledgers and manifests; their harness logic and docs/163 and docs/171 were not re-reviewed.
- The job-length decomposition was checked for circularity, counts and accounting only.
- Modification times are evidence of order, not proof of content at build time.
- "Covered" in (d) means covered by a composition of machine-checked parts joined by the arguments listed under item 6, under the Stage 1 environment assumptions (the legal-shape assumption IO-K stays open). It is not a single machine-checked theorem and not the preregistered bounded checks.

## 3. Review B: job-length decomposition and the compositional statement (verbatim)

### Independent static review: 64x64 job-length decomposition (JD) and the W48/W56 compositional statement

#### (a) Scope, method, and what could not be checked

**State reviewed.** The artifacts as committed at `fe85565`. The repository HEAD is actually `7a46792` (docs/180, the owner's decision record, committed 19:56 after `fe85565`), and an untracked `docs/183_pe2_unified_contract_amendment_proposed.md` is in the working tree. Neither changes any reviewed artifact. I modified nothing and ran no yosys, solver, simulation, synthesis, pytest, make or `tools/` program.

**Read in full.**
- Tools and tests: `tools/pe2_fr.py`, `tools/vinfra.py`, `tools/pe2_fc.py`, `tools/pe2_fc_struct.py`, the relevant part of `tools/pe2_pd.py`, `tests/unit/test_pe2_fr.py`.
- Harnesses: `formal/pe2_pd/{mx_stream_inst.vh,pd_top.sv,stubs.sv,cell_ctl.vh,cellctl_eq.sv}`, `formal/pe2_fc/{fc_top.sv,stubs_leaf.sv,ctl_top_c.sv,cell_eq_rst.sv}`.
- Documents: docs/176, 171, 175, 179, 180, 151, 177 (section 1), docs/163 sections 8.6 to 8.9, docs/101 section 13.
- RTL and configuration: the cell and control wiring of `build/pin_pe1_5/rtl/matrix/mx_stream.v`, `spec/pe1_5/candidate_configuration.yaml`, `tools/gen_params.py:99-105`, `rtl/matrix_subsystem_top.sv:27-75,473`.

**Parsed with throwaway read-only Python.**
- Ledgers `results/{pe2_fr,pe2_fc,pe2_pd,pe2_s2,pe2_s1}/ledger.jsonl`, `results/pe2_fr/plan.json` (HEAD and `e991533`), and the manifests.
- Cached build artifacts: `build/pe2_fr/jdbase/64x64k128/{base.il,base.json,base.groups.json,base.ys}`, all 65 `build/pe2_fr/models/jd_64x64k128_*/{built.json,model.ys,smtbmc_*.log}`, a 4x4 `model.smt2`, and `build/pe2_fc/struct/ref_4x4k4/*.json`.
- Git history: `git log`, `git diff --numstat`, `git show`.

**Independent recomputation.** I wrote my own cone traversal over `base.json` and reclassified every `$check` cell by the row counters it reads, without using `pe2_fc_struct.Net`. I compared that with the tool's cache and with the assertion and assumption lists of all 65 built models.

**Could not determine statically.**
- Whether `base.il` is what Yosys produces from the hashed sources. It was built at 18:00:37, before the preregistration commit, and I cannot re-elaborate.
- Whether the deleted `group.il` files had exactly the text `edit()` would produce. Only their results (lists and `model.smt2`) survive.
- Correctness of Yosys `prep`, `flatten`, `async2sync`, `chformal -lower`, of the SMT2 back end and of z3.
- Correctness of the signature tool behind REF, IDNC, XC2 and ENV, beyond reading it.
- Whether ledger timestamps are truthful. They are self-recorded on the same machine as the commits.

#### (b) Findings

| ID | Item | Severity | Finding and evidence |
|---|---|---|---|
| F-1 | 6, 7 | **MATERIAL (configuration scope, not proof soundness)** | **The checks labelled "candidate parameters" ran at TW = 8, but the candidate's engine instance has TW = 10.** Evidence: `spec/pe1_5/candidate_configuration.yaml:98` (`TW: '10'`), `tools/gen_params.py:104` (`TW=10`), `rtl/matrix_subsystem_top.sv:31` (`parameter TW = 10`) and `:473` (`mx_stream #(… .TW(TW) …)`), the same in the pinned snapshot. Against that: `tools/pe2_fr.py:29`, `tools/pe2_fc.py:20`, docs/176 lines 16, 28, 209, docs/171 line 7 ("the system uses 8-bit tags"), and every `c*` manifest (`TW: 8`). The other engine parameters match (CARB 1, NCB 1, NBW = BWR = 2, NC 2, AW = KMAX, NAW 1, SW 1, PART 1, RW/CW/KW 7/7/8). **Not affected:** the job-length invariant (P2), because in the 64x64 base model `tag0`/`tag1` feed no cell and no tag register survives, so it is structurally independent of TW; and P3, P5, CELLCTL, which are module-level. **On record only at TW = 8, at all three sizes:** P1 (`idnc_*`, `ref_*`), P4 (`xc2_*`), and the Stage 1 assertion results (`s1c_*`, `env/samp/eq/fwd_c*`). In `mx_stream.v` TW only sizes `tag0/1`, `ptag`, `stag`, `out_tag`, `out1_tag` (lines 33, 58, 63, 65, 131, 135), so a real difference at TW = 10 is implausible. It is still an unvalidated configuration under the owner's "do not generalize / do not relabel" rule. Repair: state TW = 8 in the validated domain and correct the docs/176 section 1 "candidate" column, or have the owner rule on it. |
| F-2 | 1, 3, 8 | MINOR | **The 64x64 base model, the grouping cache, and three of the 65 group models were built before the preregistration commit and reused by the ledgered runs.** Timestamps: `base.il` 18:00:37, `base.groups.json` 18:00:50, models G0, row5, row40 18:00:51 to 18:00:54; commit `e991533` is 18:02:29. The tool version that built them was an uncommitted working copy with no hash on record. Caches are keyed by an `ok` or `built.json` marker, not by source hashes (`pe2_fr.py:142,154,319`). Consequence: `jd_part_64x64k128` (`seconds: 0.0`) only evaluated its criteria on a pre-registration cache, and the manifests hash the sources at run time, not at model-build time. docs/176 line 5 discloses the pre-builds. Mitigation I verified: all sources have mtimes between 11:31 and 13:33 and unchanged git history; the three pre-built models have the same `model.ys` and the same list structure as the 62 built during the run; my independent regrouping matches. Repair: key caches on source hashes, or record the pre-build explicitly as part of the evidence chain. |
| F-3 | 5 | MINOR | **There is no cover or canary at 64x64, and the ledger holds no 64x64 satisfiability evidence.** Passing base cases are not such evidence, and smtbmc ran without `--presat`. What exists: (i) an argument: the three environment assumptions constrain inputs only, and G0 is proved invariant on the same model, so adding G0 as an assumption removes no reachable trace; (ii) local, untracked logs (`build/` is gitignored): all 64 row inductions and G0 succeed only at "step 0" after steps 2 and 1 returned SAT, which shows a state satisfying environment and G0 exists; (iii) the 4x4 covers and canary on the same recipe. Residual risk: low. Repair: record the per-step induction outcome in the ledger. |
| F-4 | 3 | MINOR | **`audit()` checks counts and the provenance of assumptions, but not the identity of the goal set.** Evidence: `pe2_fr.py:328-341`. The goal set is right by construction of `rule()` and I verified it after the fact (item 1). The edited RTLIL is deleted (`pe2_fr.py:212`), so the edit itself cannot be inspected. The unit tests cover `cells()`, `edit()` and plan limits only; `jd_groups`, `jd_partition`, `jd_model` and `audit` are untested. Repair: add a goal-set equality check to `audit()`. |
| F-5 | 6 | MINOR | **"IO-K: k <= KMAX" understates what is assumed.** `a_shape0/1` (`fc_top.sv:32-33`) also assume k >= 1, 1 <= m <= R (R/2 in SPLIT and for partition 1) and 1 <= n <= C. docs/177 IOK-6 mentions m and n only in passing. The disposition's "stated assumptions" should name the whole shape contract. |
| F-6 | 6 | NOTE | **The link from P2 to the cell proofs' `a_terms` rests on reading, not on a check.** The engine ghost (`mx_stream_inst.vh:16,18`) and the cell-harness ghost (`cell_eq_rst.sv:16,30`) have the same text, and `mx_stream.v:282-284` connects `en[(gi>=H)]`, `v_h[gi][gj]`, `f_h[gi][gj]` to the cell's `en`, `v_in`, `first_in`. I read these and they match, with KMAX = 128 <= NMAX = 128. |
| F-7 | 6 | NOTE | **Non-interference of the `PD_JL` instrumentation is machine-checked only at 4x4 default parameters** (`inst3_4x4k4`). At candidate sizes it rests on reading: the block declares only `pd_row[..].pd_en`, `n` and properties, and assigns no engine signal. `env_c*` covers `PD_S1`, not `PD_JL`. |
| F-8 | 6 | NOTE | **P1 and P4 are structural at every size** (signature tool, no solver), and the final step from P1 to P5 to the conclusion is a written induction over cycles, not machine-checked at any size. docs/171 7.6 and docs/176 8.4 say so. |
| F-9 | 4, 6 | NOTE | **Environment restrictions of the JL and S1C models.** Operand write ports are tied to 0 and `out_ready` is registered (low in the first cycle after reset). I checked on the cached `ref_4x4k4` netlists that no `wa_*`/`wb_*` input lies in the transitive cone of `en`, `enp`, `conflict` or the 13 control outputs, so the tie-off does not restrict control. At 64x64 this is by reading only. Reset is modelled clock-synchronously (`async2sync`). |
| F-10 | 2 | NOTE | **"k = 2" is in smtbmc steps.** Clocked `$check` cells are lowered with sampling registers (A initialised true, EN false; `model.smt2` `fc_top_i`). In real-state terms the step is a 1-induction and the 3-step base case checks real states 0 and 1. That is sufficient; the logs show the full window was needed. |
| F-11 | 8 | NOTE | **"Preregistration before execution" rests on self-recorded times.** Commit `e991533` is 18:02:29, the first ledger line 18:02:36, the first JD line 18:17:46 (after FR-A1 at 18:14:10). The ledger was committed in one piece at 18:37:23. The order is consistent but not independently timestamped. |
| F-12 | 3 | NOTE | **JD manifests omit the included `formal/pe2_pd/cell_ctl.vh`** (unchanged since `a0e91f5`) and carry `size`/`group` rather than explicit engine parameters. |

#### (c) Per-item verdicts

**1. Assertion partition: confirmed, no defect.**
- How it assigns: `jd_groups` (`pe2_fr.py:149-177`) puts each non-assume `$check` cell in `g0` if the combinational cone of its `A` and `EN` reads no `dut.pd_row[i].pd_col[j].n` register, otherwise in `row<i>`. A cell reading two rows is reported as a problem, which makes `jd_partition` fail and `jd_model` raise. Assumptions go to `env`, covers to `cover:*`.
- Disjoint and covering: the map is a function over all `$check` cells. `rule()` (`pe2_fr.py:202-208`) indexes it with a hard key lookup, so an unclassified cell raises.
- My recomputation on `base.il` / `base.json`: 12,425 `$check` cells = 12,420 assert + 3 assume + 2 cover. The cache keys equal the RTLIL cell set. My own cone traversal has zero disagreements with the tool's grouping over all 12,420.
- Per row i: the 64 `jl_n` and 64 `jl_terms` cells read exactly counter (i, j) for j = 0..63, each once; the 63 `jl_col` cells read (j, j+1); `jl_g0` reads (i, 0).
- G0 is exactly 64 x line 30 (`jl_kb`), 63 x line 40 (`jl_chain`), and `jl_h0/h1/p0/p1/m1`.
- Built models: the union of the assert lists of the 65 `built.json` files equals the 12,420 assert cells, each exactly once.
- Counts: 3RC + 2R + 4 = 12,288 + 128 + 4 = 12,420 = 132 + 64 x 192. This matches the generate structure of `mx_stream_inst.vh:12-50`, the monolithic records (`jlc_*_64x64k128`: 12420/3/2) and `jd_part_64x64k128`.
- Same model as the monolithic property: same three source files (hashes equal in the `jlc_ind_64x64k128` and JD manifests), same top `fc_top`, same `chparam` values, same `prep; flatten; opt_clean -purge`. The one difference is `-DPD_RST_FREE`, which weakens `a_reset` only (I checked the cell is the line-28 form).
- Residual: F-2.

**2. Assumption dependencies and circularity: acyclic and sound, no defect.**
- G0 model: assumes exactly `a_reset`, `a_shape0`, `a_shape1`. No row property is present in any flavour.
- Row i model, all 64 verified from `built.json`: assumes those three plus exactly the 132 G0 cells; asserts exactly row i's 192; the intersection of goals and assumptions is empty; no other row's property is present.
- Graph: environment to G0 to each row, no back edge.
- Soundness of assuming G0 at every step of the row induction, including the last: G0 is established (base 3, induction) on the same `base.il`, under the same three assumptions and the same free reset, with no further assumption. So G0 holds at every step of every trace of the model that satisfies the environment. Constraining the row base and step with G0 therefore excludes no reachable trace, and the row result holds on all environment traces. Assuming it in the checked cycle is covered by "at every step".
- I found no gap in environment or reset treatment between where G0 is proved and where it is assumed. The conversion changes only the `FLAVOR` string, so enable, trigger and sampling are unchanged.
- Base depth: base `-t 3`, induction `-t 2 -i`. Every induction log shows success at step 0, so the full window was needed and is covered by the base (F-10).

**3. RTLIL editing: no defect found; robustness gaps F-4, F-2.**
- `cells()` recognises exactly `  cell <type> <name>` through `  end`. Attributes at two-space indent travel with the following item; process bodies are untouched.
- `edit()` acts only on `$check` cells. It converts only when the flavour is `assert` and asserts that the replacement changed something.
- A name collision would need a public cell named like an auto-generated one; the key set equals the RTLIL set, so none occurred.
- Failure modes are fail-safe: an unparsed cell stays an assertion and trips the count audit; an empty or wrong-size goal set trips the count; an unprovenanced assumption trips the name-set comparison.
- No cutpoint, abstraction or assume-at-boundary is applied in JD. `cutpoint` appears only in CORR-EQ. The JD passes are `opt_clean -purge; async2sync; chformal -lower; dffunmap`, the same as the monolithic flow. The base has zero `$anyseq`/`$anyconst`/`$initstate` cells: the stub free values drive nothing the JL properties read and were purged.
- The model is the previously accepted control abstraction; JD adds no new one.

**4. Reset: adequate.**
- `a_reset` is `!init || !rst_n` with `init` initialised to 1: reset is forced in cycle 0 and free afterwards.
- Every JL property is guarded by `rst_n`; the ghost counters and engine registers reset asynchronously.
- From reset: base case (real states 0 and 1). The induction starts from an arbitrary state with arbitrary `init`, so a window may begin in, contain or follow a reset cycle. That covers mid-run resets and includes first-cycle-only reset as a special case.
- The JL properties use no `$past` and no `$initstate`. The only init values are `init` and the sampling registers.
- Limits: clock-aligned reset model (F-9).

**5. Non-vacuity: sufficient by argument, thin by recorded evidence; residual risk low (F-3).**
- Contradictory assumptions at 64x64 are excluded by the G0 proof plus input-only environment assumptions, not by a cover.
- Antecedent vacuity is not an issue for `jl_n` (no antecedent). For `jl_terms` and `jl_g0` it is shown at 4x4 only (`jd_row3_cover`, `jd_row2_cover`, `jd_row3_canary`).

**6. Coverage of the equivalence premises.**

| Premise | 4x4 (KMAX 4) | 16x16 (KMAX 128) | 64x64 (KMAX 128) | Qualification |
|---|---|---|---|---|
| P1 control identical at W48/W56; concrete = abstraction | `idnc_4x4k4`, `ref_4x4k4` | `idnc_16x16k128`, `ref_16x16k128` | `idnc_64x64k128`, `ref_64x64k128` | Structural only; **TW = 8, not the candidate's 10 (F-1)**. Default-parameter `idn2_*` exists and is not relied on. |
| P2 each cell accepts at most KMAX terms | `jlc_base/ind/ind_rst_4x4k4`; also `jd_*_4x4k4` | `jlc_base/ind/ind_rst_16x16k128` | `jd_part_64x64k128`, `jd_g0_base/ind`, 64 x `jd_row<i>_base/ind` (pe2_fr); `jlc_base_64x64k128` established; `jlc_ind_64x64k128` TIMEOUT preserved | Solver; candidate CARB/NBW/NCB; TW-independent (verified); free reset; conditional on the shape assumption; no 64x64 cover (F-3). |
| P2 carried to the concrete engine | `ref_4x4k4`, `cellctl_base/ind` | `ref_16x16k128`, `cellctl_*` | `ref_64x64k128`, `cellctl_*` | Non-interference of the JL instrumentation by reading at these sizes (F-7); the `a_terms` link by reading (F-6). |
| P3 W56 cell = sign extension of W48, equal flags and pipeline, also across resets | `cell_base`, `cell_induction_k2` (pe2_s2); `cellrst_base/ind/cover/canary` (pe2_fc) | same | same | Module-level, size-independent; S = 24, at most 128 terms; k = 2 per AM-1. `cell_induction` at k = 1 NOT ESTABLISHED is preserved. |
| P4 identical interconnect, bit-uniform read-out, equal converter side inputs | `xc2_4x4k4` | `xc2_16x16k128` | `xc2_64x64k128` | Structural only; TW = 8 (F-1). `xc_4x4k4` NOT ESTABLISHED is preserved. |
| P5 converter gives the same word on sign-extended input | `conv_equiv`, `conv_cover`, `conv_canary` (pe2_s2) | same | same | Module-level; differential; the 48-bit domain only (docs/151). |
| Stage 1 interface assertions (supporting, not a premise of the conclusion) | `s1c_*_4x4k4`; `env/samp/eq/fwd_*_c4x4k4` | `s1c_*_16x16k128`; `*_c16x16k128` | `s1c_*_64x64k128`; `*_c64x64k128` | TW = 8 (F-1). |
| Composition step P1 to P5 to equal result words | written argument | written argument | written argument | Not machine-checked at any size (F-8). |
| IO-K / shape contract | assumed | assumed | assumed | OPEN (F-5). |

- No premise at 64x64 rests on default-parameter records, on smaller sizes, or on nothing. P1 and P4 are structural at every size, as they are at 4x4 and 16x16.
- docs/176 section 1 matches the records for every row I sampled (manifests of `jl2_*`, `idn2_*`, `jlc_*`, `s1c_*`, `xc2_*`, the miters, `conv_equiv`, `cell_induction_k2`). Its one error is the "candidate TW = 8" column (F-1).
- **Is "at 4x4, 16x16 AND 64x64" supported premise by premise?** Yes, at the configuration actually run. 64x64 now has the same premise coverage as 4x4 and 16x16. It is not supported as a statement about the candidate configuration unless TW is addressed.
- **"Stated assumptions and validated domains" must include:**
  - the full shape contract at `start` (1 <= k <= KMAX; m; n), which is IO-K and open;
  - registered `out_ready`; engine in isolation; clock-aligned reset;
  - NC 2, NCB 1, CARB 1, NBW 2, PART 1, AW = KMAX, NAW 1, **TW 8**;
  - square sizes 4x4 (KMAX 4), 16x16 and 64x64 (KMAX 128);
  - W in {48, 56}, S = 24, at most 128 terms per job per cell;
  - the converter only differentially, on sign-extended 48-bit inputs;
  - the composition step as a written argument, and P1/P4 as structural checks.

**7. Over-generalization: none found.**
- docs/176 section 4, section 7 and 8.4, docs/179 section 3, and docs/101 section 13 each exclude full-range W56 converter correctness (AE-1 open, docs/151), untested configurations, Architecture B and W = 64.
- Whole-engine equivalence at 64x64 is recorded as NOT ESTABLISHED and left to the owner.
- History is preserved and not relabelled: `jlc_ind_64x64k128` TIMEOUT; `miter_bmc_d12`, `miter_cover_d12`, `miter_rst_bmc_d10` TIMEOUT; `control_cone`, `xc_4x4k4`, `ghost_4x4k4` NOT ESTABLISHED; `f1`, `f4`, `f6`, `s1abs_bmc_d20` TIMEOUT.
- The pe2_fc, pe2_pd, pe2_s2 and pe2_s1 ledgers have no commits after their own activities, and every ledger diff is additions only.
- The one over-statement is the label "candidate parameters" for TW (F-1).

**8. JD ledger consistency: confirmed.**
- 193 planned and 193 result lines, strictly alternating; ids and times monotone; no name planned or resulted twice.
- The plan at HEAD equals the plan at `e991533` plus exactly `envneg_4x4k4` and `refd_4x4k4`. No preregistered entry changed. Section 3 of docs/176 is byte-identical to the preregistered text.
- Every ledger line matches its plan entry (mode, depth, reserve), its manifest (key, config), its command (`-t`, `-i`, `-c`) and the expected counts.
- Outcomes: 189 ESTABLISHED, 4 canaries found; total 1,053.8 s.
- JD at 64x64: `jd_part` established (12,420 = 132 + 64 x 192, no problems); `jd_g0_base` 0.6 s; `jd_g0_ind` 2.8 s; 64 row bases 0.9 to 1.0 s (63.3 s); 64 row inductions 11.4 to 19.0 s (948.8 s). All are solver PASS with 192/135/0, 132 converted, 12,098 removed.
- JD at 4x4: 14 records as claimed.
- JD manifests: repository revision `37b95b6`, clean; the tool hash equals `git show 37b95b6:tools/pe2_fr.py`; the JD functions are unchanged between `e991533` and `37b95b6`.
- Caveats: F-2, F-11.

#### (d) Overall conclusion

**NO MATERIAL DEFECT FOUND in the job-length composition; but the 64x64 compositional statement is NOT fully supported: premises P1 (control identity and refinement, `idnc_*`/`ref_*`) and P4 (interconnect and read-out, `xc2_*`), and the Stage 1 assertion results, are on record only at tag width TW = 8, whereas the candidate configuration's engine instance has TW = 10 (`spec/pe1_5/candidate_configuration.yaml:98`, `tools/gen_params.py:104`, `rtl/matrix_subsystem_top.sv:31,473`). The same gap exists at 4x4 and 16x16. The statement is supported premise by premise at 4x4, 16x16 and 64x64 only for the validated configuration with TW = 8 stated explicitly; the 64x64 job-length premise itself is TW-independent and established.**

#### (e) Limitations of this static review

- Nothing was re-elaborated or re-solved. Every verdict of ESTABLISHED is taken from the ledger and the saved logs.
- My partition and assumption checks are on cached, untracked `build/` artifacts. They agree with the ledger, but their link to the hashed sources rests on timestamps and on the recorded `base.ys`, not on a rebuild.
- The edited RTLIL was deleted. I checked its consequences, not its text.
- The structural premises depend on `tools/pe2_fc_struct.py`, which I read but did not test.
- Yosys, the SMT2 back end and z3 are trusted.
- The composition step and the F-6, F-7 links are arguments I read, not checked artifacts.
- The write-port independence check was done on 4x4 netlists only.
- The claim that TW = 10 is the candidate's engine tag width comes from the spec file, the parameter generator and the subsystem top. I did not inspect a built simulation.
- Timestamps are self-reported.
- I did not review `formal/pe2_fr/sc_couple.sv` or the CORR method beyond what item 6 needed.
