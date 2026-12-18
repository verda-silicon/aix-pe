# 219. PE-2 provenance completion and contract review decisions: submission

> Status: **SUBMISSION; STOPPED FOR JOINT REVIEW** (owner, docs/210 item 11). No Stage 3 RTL was implemented; no functional RTL was modified; no production default was changed; Architecture B is not adopted; `aix-arch` was not modified; the tag `pe1_5-conditional-closure` (`be36f63`) is unaltered; CI was not triggered (NO RESULT — ACCOUNT BILLING REFUSAL). Preserved as instructed: the six passes of docs/208 with their four failures; the formal budget of that round as unused; the committed-tree result at `eec92aa` of 284 passed and one skipped with the stated exclusions.

## 1. Results in one table

| item (docs/210) | outcome | document |
|---|---|---|
| 2 provenance completion | **ACCEPTANCE CRITERIA MET.** Five validations before any pass; four passes, each once, all as declared beforehand; cumulative 10 of 10. The TW 8 negative control is refused on the elaborated value; at 64 x 64 all seventeen engine parameters read back equal to the candidate | docs/211 |
| 3 full-candidate formal campaign | **released, preregistered, executed: 21 of 21 checks ended as their acceptance criteria require** (12 structural ESTABLISHED and the negative control FOUND; 7 solver ESTABLISHED and the canary FOUND). **41.3 of 7,200 solver-seconds**; no timeout, error, refusal or retry. Sufficiency review found no missing obligation: the historical formal configuration differs from the candidate in TW only | docs/212, docs/214 |
| 3 disposition | updated within scope, **for the owner's confirmation**: conditional compositional equivalence at 4x4, 16x16 and 64x64 at the candidate's isolated-engine parameters, same assumptions and domains. IO-K and the converter-domain restriction preserved. No candidate simulation coverage and no Architecture B correctness inferred | docs/214 section 3 |
| 1 evidence correction | recorded: simulation at TW 10, CARB 0, NBW 1; historical formal at TW 8; three categories kept apart; nothing invalidated; S1-F not reopened | docs/213 |
| 4 admission and PE reports | clauses AV-1 to AV-12, PR-1 to PR-3e | docs/215 |
| 5 safe RELEASE | Q1, Q2, Q3 compared; nothing selected | docs/216 |
| 6 Reference–Operand Binding | three obligations; consumer clauses RC-M1 to RC-X2 | docs/217 |
| 7, 8, 9 Stage 3 | dual-baseline matrix inside 235 runs; reference configuration revision 2; formal proposal reconciled to 9,900 s; nothing released | docs/218 |
| 10 CI and records | CI not triggered; tool and map versioned with scope; record-test changes in section 6 | docs/211 section 2; section 6 |

## 2. What must be read with the favourable results

| | |
|---|---|
| an unexplained slow elaboration | one model of the campaign (`fwd10_base`) took 3,254 s to elaborate against 121 s for the same recipe with one more define. Cause not determined. The model passed its audit and read-back and its checks passed (docs/214 section 4) |
| the cover run | reached at step 6; it shows non-vacuity, not a completed job of more than 32 rows; my depth estimate in the preregistration was wrong in the harmless direction |
| a concurrent load | I ran the unit tests during one solver check; its 18.3 s is probably inflated; far inside the limit |
| ordering weakness of the plan | the supporting solver checks were ordered before the four 64 x 64 structural checks, with a stop rule that an infrastructure error ends the campaign. Had the slow elaboration failed, the essential 64 x 64 premises would not have been started. It did not fail; the ordering was a poor choice of mine |
| evidence kind | the equivalence remains a composition: structural identities, module-level solver results, a structural transfer of the job-length results, and a WRITTEN composition step. Reduced sizes 4 x 4 and 16 x 16 are declared reductions. One toolchain; no independent review of this campaign |
| the candidate file | its entries RW '4', CW '4', KW '5' are default texts the build never uses (7, 7, 8 are built). `spec/` is pinned and was not edited |
| simulation | **no isolated-engine simulation evidence exists at the candidate configuration** |

## 3. Execution accounting of the whole round

| class | authorized | executed |
|---|---|---|
| elaboration-only passes of project designs (provenance) | 4 (cumulative 10) | 4, all OK (cumulative 10: 4 failed earlier, 6 OK) |
| campaign structural checks | 13 | 13 |
| campaign solver checks | 8 | 8 |
| campaign solver time | 7,200 s; 900 s per check | 41.3 s; maximum 18.3 s. The remainder expires |
| toy elaborations (self-tests, no solver) | permitted | `tests/unit/test_cprov.py`, repeatedly |
| toy solver time | none released | 0: `tests/unit/test_vinfra.py` was not run |
| project RTL simulation | 0 | 0 |
| synthesis | 0 | 0 |
| functional RTL modification | 0 | 0 |
| Stage 3 execution | 0 | 0 |
| CI | not triggered | not triggered |
| `aix-arch` | read-only | `git show` at `b8954259` of one document; `git rev-parse`; nothing written |

## 4. Files

| | |
|---|---|
| documents | docs/210 to docs/219; docs/101 section 18 appended; README status and index |
| tools | `tools/cprov.py` (cprov-1.2), `tools/cprov_parameter_map.yaml` (pmap-1.1: two keys added, no entry changed), `tools/pe2_cprov_run.py` (second authorization; the first entry point now refuses to run), **new** `tools/pe2_cc.py` |
| results | `results/pe2_cprov/`: `expect_r2.json`, `attempts_r2.jsonl`, `pass_r2_*.json`, `dryrun_r2.json`; the earlier files byte-identical. `results/pe2_cc/`: `plan.json`, `ledger.jsonl`, `attempts.jsonl`, `manifests/` |
| not changed | `rtl/`, `formal/`, `model/`, `spec/`, `config/`, `legacy/`, `tools/vinfra.py`, every recorded runner, every earlier ledger and manifest, docs/60, docs/39, every document numbered below 210 except the register |
| commits before execution | `6392cba` the decision; `d94181c` tool, rehearsal tests and declared expectations, before the passes; `b5e2b4f` preregistration and runner, before the first check |

## 5. Unit tests

Run on the committed tree, with the same three solver-invoking files excluded as before (`test_vinfra.py`, `test_pe2_s21_cone.py`, `test_pe1_4_closure.py`); `test_cprov.py` elaborates toy modules with Yosys and runs no solver. Result: section 7.

## 6. Record tests changed in this round (exact diffs and rationale)

**One earlier test of mine, `tests/unit/test_pe2_infra_release_record.py`, one line:**

```diff
-    for doc in git("diff", "--name-only", BASE, "--", "docs").split():
+    for doc in git("diff", "--name-only", BASE, "eec92aa", "--", "docs").split():
```

Rationale: the line compared the previous submission's base against the WORKING TREE and required every changed document to be numbered 203 to 209; any later document fails it. It now compares the fixed range of that submission, `4fdbbae..eec92aa`. Its other assertions are unchanged and still hold on the current tree (protected paths unchanged since `4fdbbae`; docs/171 byte-identical; the six-pass record; the amendments append-only). This is the same defect I corrected in three tests in the previous round and missed in this fourth one. No assertion about recorded evidence was weakened. No historical test other than this one was modified; the earlier modifications (docs/193 section 5, docs/209 section 5) stand exactly as recorded.

**`tests/unit/test_cprov.py`:** extended (rehearsal tests, runner tests, version and frozen-record test). Two existing lines changed: the import line (`re` added); the path of the recorded negative-control read-back, from `pass_tw8_4x4k4.json` (never produced: that pass failed) to `pass_r2_tw8_4x4k4.json`, so that ST-2 on the engine now runs instead of skipping. The toy instrumentation text gained a second block.

**New:** `tests/unit/test_pe2_provenance_completion_record.py`. Its scope checks use the fixed base `eec92aa` for protected paths and an open-ended pattern for new documents.

## 7. Committed-tree result

At commit `4070ba0` (clean tree): **300 passed, 0 skipped, 0 failed**, three solver-invoking files excluded as stated in section 5. Against `eec92aa` (284 passed, 1 skipped): the skipped engine replay of the negative control now runs and passes; 10 further tests in `test_cprov.py`; 5 in the new record test. This section was added in the following commit, which changes this document only; the suite was run again on that commit before pushing.

## 8. Decisions requested

| # | decision |
|---|---|
| 1 | confirmation, or correction, of the updated equivalence disposition (docs/214 section 3) |
| 2 | whether the slow elaboration and the candidate file's inaccurate width entries need any action |
| 3 | admission: the update path or readiness evidence by which the PE holds authoritative region state (docs/215 section 6) |
| 4 | safe RELEASE: whether the manager-side interlock becomes a requirement; the identity reuse rule; whether "the system manager is the only source of region references" becomes a clause (docs/216 section 6) |
| 5 | Reference–Operand Binding: the architecture-level definition of tensor identity and version, and whether an identity value is carried in the command (docs/217) |
| 6 | Stage 3: the dual-baseline matrix, the selection of 14 workloads for baseline C, reference configuration revision 2, and the 9,900 s formal proposal (docs/218); the three prerequisites remain NOT MET |
| 7 | CI: billing, then which revision and workflow |
