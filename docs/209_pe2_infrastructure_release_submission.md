# 209. PE-2 contract decisions and verification infrastructure release: submission

> Status: **SUBMISSION; STOPPED FOR JOINT REVIEW** (owner, docs/203 item 11). **One part of the release was not achieved and is reported first: the configuration-provenance work package did not meet its acceptance criteria within its limits, so the conditional TW = 10 campaign was NOT run.** No Stage 3 RTL was implemented; no functional RTL was modified; no production default was changed; Architecture B is not adopted; `aix-arch` was not modified; the tag `pe1_5-conditional-closure` (`be36f63`) is unaltered; CI was not triggered (NO RESULT — ACCOUNT BILLING REFUSAL). Recorded at the owner's instruction: at `4fdbbae` the committed tree passed 270 unit tests with the three tool-invoking files excluded.

## 1. The unfavourable result

| | |
|---|---|
| what was authorized | the provenance work package within six elaboration-only passes; then, if its acceptance criteria were met, the targeted TW = 10 campaign |
| what happened | the nine components were implemented and the nine self-tests pass on the toy module. On the engine, **all four counted formal-flow passes failed**: the read-back script lacked Yosys's `proc` step, which the JSON writer needs for modules with clocked processes. The toy module had none, so the self-tests did not catch it; and the pass runner did not stop at the first failure, so one defect consumed four passes. Both are the implementer's errors. The two simulator passes succeeded. **Six of six passes used** |
| what was not done, because the limit was exhausted | the TW = 8 against TW = 10 negative control on an actual elaboration of the engine; the acceptance dry run for the three sizes |
| consequence | **work package acceptance: NOT MET. TW = 10 campaign: NOT RELEASED, NOT RUN; 0 of 7,200 solver-seconds used; no retry.** TW = 10 candidate equivalence remains NOT ESTABLISHED; the disposition "WITH TW=8" is unchanged |
| exact remaining obligation | four further elaboration-only passes of the unmodified engine with the corrected script (a new authorization; no solver, no simulation), then the runner integration, then the campaign as already specified |
| evidence | docs/208; `results/pe2_cprov/attempts.jsonl` |

## 2. A finding the two successful passes produced

The Stage 1 and Stage 2 isolated-engine simulation bench elaborates the engine at **TW = 10, CARB = 0, NBW = 1**. The candidate has CARB = 1 and NBW = 2. The provenance check refused the label "candidate" for it on the actual elaborated parameters (docs/208 section 4). So the simulation baselines and the formal results differ in three engine parameters (tag width, CARB, NBW), and **no isolated-engine evidence, in either flow, is at the full candidate engine parameters.** Nothing is relabelled: the simulation baselines were recorded as the pinned engine in the bench's `full_streaming` configuration and remain that. The consequence for Stage 3's D-1 comparison is flagged in docs/207 section 7.1.

## 3. What is submitted

| the owner's stop condition (docs/203 item 11) | document | state |
|---|---|---|
| revised authority and shared-authorization clauses | docs/204; amendments appended to docs/115, docs/128, docs/112, docs/129 | written |
| region-quiescence and Reference–Operand Binding requirements | docs/205 | written |
| updated aliasing responsibility matrix | docs/206 | written; every path OPEN; wraparound safety NOT ESTABLISHED |
| updated proposed Stage 3 contract | docs/207 sections 1 to 6 | written; Stage 3 NOT STARTED |
| provenance implementation and self-test evidence | docs/208; `tools/cprov.py`, `tools/cprov_parameter_map.yaml`, `tools/pe2_cprov_run.py`, `tests/unit/test_cprov.py`, `results/pe2_cprov/` | implemented; **acceptance NOT MET** |
| targeted TW = 10 verification results | - | **none: its conditional release criteria were not met** |
| complete execution accounting | docs/208 section 7 | written |
| revised Stage 3 budget proposal | docs/207 section 7 | 235 simulation runs, 10,800 solver-seconds, 6 synthesis runs; the TW = 10 campaign removed from it, not double-counted; nothing released |
| record of the decision; register | docs/203; docs/101 section 17 | - |

## 4. Points for the joint review

1. **Whether to authorize four more elaboration-only passes** so that the provenance work package can be completed and the TW = 10 campaign released under its existing limits (docs/208 section 6).
2. **Admissibility at acceptance has no enforcement point yet** (docs/204 section 3): a local state observation by the PE, an attestation by the issuer and system manager, or both. Under the second it is an integrated-verification obligation, not a PE property.
3. **The safe-RELEASE condition is enforced by no hardware** (docs/205 RQ-6): the existing L1 accepts a RELEASE issued too early. The system-manager guarantee RQ-5 is normative and unverified; RQ-10 lists what additional enforcement could look like if it cannot be established.
4. **The Reference–Operand Binding has owners and no mechanism** (docs/205 Part II): the PE validates the bound and everything visible; a stale set that still bounds the data is not detectable by the PE.
5. **Stage 3's baseline configuration** (docs/207 section 7.1): the recorded isolated-engine baselines are not at the candidate's CARB and NBW.
6. **Reference configuration** (docs/207 sections 2 to 5): the proposed states and commit; two choices left for the final text (a duplicate write invalidates the configuration; a start without references is not launched while a configuration is pending).

## 5. Record-test changes in this submission: exact diffs and rationale

**5.1 A historical test** (`tests/unit/test_pe2_final_residue_record.py`, added with docs/179), changed because the owner ordered docs/115 and docs/128 revised (docs/203 item 1):

```diff
@@ -39,7 +39,10 @@ def test_dispositions_are_recorded_without_overclaiming():
 
 def test_earlier_records_engine_and_contract_are_untouched():
     diff = subprocess.run(["git", "diff", "--name-only", "fe81ec6", "HEAD", "--", "rtl", "legacy", "provenance", "model", "formal/pe2_s1", "formal/pe2_s2", "formal/pe2_pd", "formal/pe2_fc", "results/pe2_s1", "results/pe2_pd", "results/pe2_fc",
-                           "results/pe2_ae14", "results/pe2_ae14b", "docs/128_pe2_implementation_contract_proposed.md", "docs/115_pe2_command_and_descriptor_interface.md", "docs/171_pe2_final_targeted_formal_activity.md", "docs/163_pe2_proof_decomposition.md", "spec"],
+                           "results/pe2_ae14", "results/pe2_ae14b", "docs/171_pe2_final_targeted_formal_activity.md", "docs/163_pe2_proof_decomposition.md", "spec"],
                           cwd=ROOT, capture_output=True, text=True).stdout.split()
     assert diff == []
+    for doc in ("docs/128_pe2_implementation_contract_proposed.md", "docs/115_pe2_command_and_descriptor_interface.md"):      # the owner ordered these two PROPOSED texts revised (docs/203 item 1): the original text stays an unmodified prefix; the amendment is appended
+        old = subprocess.run(["git", "show", "fe81ec6:" + doc], cwd=ROOT, capture_output=True, text=True).stdout.rstrip("\n"); now = open(os.path.join(ROOT, doc)).read()
+        assert now.startswith(old) and (now.rstrip("\n") == old or now[len(old):].lstrip("\n").startswith("## AMENDMENT by the owner's decision"))
     tag = subprocess.run(["git", "rev-parse", "--short", "pe1_5-conditional-closure^{commit}"], cwd=ROOT, capture_output=True, text=True).stdout.strip(); assert tag == "be36f63"
```

| | |
|---|---|
| what it protected | the listed earlier records, the engine and the two proposed contract documents byte-identical to `fe81ec6`; the closure tag |
| why it had to change | the owner's instruction to revise docs/115 and docs/128 cannot be carried out with those two files byte-identical |
| what changed | ONLY those two files leave the byte-identity list. For them the test now requires that the text of `fe81ec6` is an unmodified PREFIX of the file and that anything after it begins with the owner-amendment heading. Every other path in the list, docs/171 included, and the tag check are unchanged |
| is the protection kept | the original text of both documents still cannot be edited or deleted; only an appended, marked owner amendment is admitted. `spec/` stays pinned: the parameter map was placed under `tools/` for that reason |

**5.2 Three record tests of the implementer's own earlier submissions** (`test_pe2_contract_design_record.py`, `test_pe2_contract_review_record.py`, `test_pe2_joint_review_record.py`). Each asserted "this submission changed nothing under `rtl`, `formal`, `tools`, `results`, `model`, `spec` ..." by comparing its base commit with the CURRENT tree, which made every later authorized addition (here: `tools/cprov.py`, `results/pe2_cprov/`, the amendments) a failure of an unrelated test. Each comparison now names both ends of its own submission:

```diff
-["git", "diff", "--name-only", "fe85565", "--", ...
+["git", "diff", "--name-only", "fe85565", "9daae88", "--", ...
-out = git("diff", "--name-only", "9daae88", "--", ...
+out = git("diff", "--name-only", "9daae88", "d71bea0", "--", ...
-out = git("diff", "--name-only", "d71bea0", "--", "rtl" ...        (and the list of changed documents and tests of that submission)
+out = git("diff", "--name-only", "d71bea0", "4fdbbae", "--", "rtl" ...
```

| | |
|---|---|
| is the protection kept | yes, and made permanent: each test states a fact about a fixed commit range that can no longer be invalidated or satisfied by later work. Their other assertions (the register is append-only against the base commit; docs/171 byte-identical to `fe81ec6`; the documents' content) still read the current tree and are unchanged |
| what protects the current tree now | the new record test of this submission (`test_pe2_infra_release_record.py`): `rtl`, `formal`, `model`, `spec`, `config`, `legacy`, `provenance`, earlier results and ledgers, and `tools/vinfra.py` with the recorded runners, unchanged against `4fdbbae`; the four amended documents append-only; the register append-only |

No historical evidence (ledger, manifest, result file, document body) was modified. docs/171 is byte-identical to its original.

## 6. Unit tests

Before commit: 280 passed, 1 skipped (the ST-2 replay on the engine, section 1), with `test_vinfra.py`, `test_pe2_s21_cone.py`, `test_pe1_4_closure.py` excluded from that run; `test_vinfra.py` was run separately once (6 passed) as the work package's "existing infrastructure self-tests". `test_cprov.py` is a fourth tool-invoking file (Yosys elaboration of a toy module; no solver) and is included. The result on the COMMITTED tree is in the closing message.

## 7. Decisions requested

1. Four further elaboration-only passes to complete the provenance work package; the TW = 10 campaign then proceeds under the limits already given, or is re-released.
2. The admissibility mechanism (AD-1 to AD-3) and the form of the PE reports.
3. Whether additional enforcement of safe RELEASE is to be designed now or only if the system-manager guarantee fails verification.
4. The Reference–Operand Binding mechanism (architecture) and the producer contract's schedule.
5. Stage 3: the baseline configuration for D-1; the two open choices of the reference configuration; the three prerequisites.
6. CI: billing, then the revision and workflow.
