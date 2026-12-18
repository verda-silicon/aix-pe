# 193. PE-2 contract design review: submission of the corrected dispositions, provenance requirement, contract alternatives, arena assessment and readiness matrix

> Status: **SUBMISSION; STOPPED FOR JOINT CONTRACT REVIEW** (owner, docs/187 item 10). Documentation only. **Executed since `9daae88`: 0 solver-seconds, 0 simulations, 0 synthesis or STA runs, 0 numerical experiments, no DSE.** No RTL, harness, tool, ledger, manifest, contract document, production default or historical evidence was changed. Stage 3 is not started. `aix-arch` was not modified (read earlier at `b8954259`; its head has since moved under another session and was not re-read). The tag `pe1_5-conditional-closure` (`be36f63`) is unaltered. CI was not triggered.

## 1. What is submitted

| owner's item (docs/187) | document | one-line content |
|---|---|---|
| 1, 2, 4 corrected formal dispositions | docs/188 | S1-F closed in its original scope with the recorded limits of the review; **CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4, 16x16 AND 64x64 WITH TW=8**; the 4 x 4 / 16 x 16 disposition revised to carry TW = 8; TW = 10 NOT ESTABLISHED; tag-dependent against parameter-independent properties; a minimal TW = 10 plan (21 checks against 193), not authorized |
| 3 configuration provenance | docs/189 | PROPOSED requirement CP-1 to CP-8; not implemented |
| 5 contract alternatives | docs/190 | manager port MP-1 to MP-4 by authority, atomicity, ordering, arbitration, progress, verification; several commands per entry MC-1 to MC-4; reference sharing RS-1 to RS-3; context invalidation CI-1 to CI-4; reset RL-1 to RL-4. Nothing selected |
| 6 reusable arenas | docs/191 | FULL single-long-product mapping; conditions for A and B to share an arena; four lifetimes; eleven aliasing paths; SPLIT admission alternatives SA-1 to SA-5; proposed clauses RA-1 to RA-9 |
| 7, 8 Stage 3 readiness | docs/192 | prerequisites P-1 to P-9 against deliverables D-1 to D-4; the circular gate removed; the IO-K reading as decided |
| 9 CI; the record-test diff | sections 4 and 5 below | - |
| record of the decision; register | docs/187; docs/101 section 15 | - |

## 2. Corrections of the implementer's own earlier text, found while doing this work

| where | what was wrong | corrected in |
|---|---|---|
| docs/183 PA-U3 (b) | it called the PE port "the manager" of regions the PE's commands acquire. By reading of the existing RTL, port 0 issues only SEAL; ACQUIRE, RELEASE and QUERY reach the L1 through port 1. The clause conflated the L1 manager port with the party that decides the operations, and its stated reset consequence holds for one alternative only | docs/190 section 0 |
| docs/184 section 3.2 | "ring 3 to 4" for one arena per K-block was presented without saying it is a count for correctness, not for the load path's rate: serial preparation of one block is at least 256 cycles against an array interval of 128 | docs/191 section 3.3 |
| docs/185 section 1, E-7 | the tied-off refined engine was listed as an entry gate: circular | docs/192 section 1 |
| docs/186 section 5 | it did not say that the formal and the simulation evidence are at different tag widths | docs/189 section 4: by reading, the simulation bench declares TW = 10; the formal checks used 8 |

Each earlier document carries an appended dated pointer; none was otherwise edited.

## 3. Points the joint review should see first

1. **The manager port in every recorded run is the system-side port.** The real choice is who DECIDES acquisitions and releases (the PE's issuer or upstream), and with it who cleans up after a PE reset and who guarantees token lifetime (docs/190 section 1).
2. **A shared arena cannot be acquired through the command interface as written:** one `fetch` descriptor is one ACQUIRE; two descriptors naming one entry would have the second refused (docs/191 section 5, G-1).
3. **Generation-wraparound safety under a ring is NOT ESTABLISHED.** Context invalidation closes one of eleven aliasing paths; four rest on assumptions about parties the PE cannot check, and the pairing of a reference set with an operand state has no mechanism at all (docs/191 section 6).
4. **Two unrelated long products in SPLIT** fit eight entries only with minimum rings and no margin; five admission alternatives are listed, and the PE-side rule is that no product is accepted to wait for entries (docs/191 section 7).
5. **Stage 3 has three unmet prerequisites,** none of which needs Stage 3 work: the numerical architecture, clause-level contract approval, and the stage contract with a budget (docs/192).

## 4. CI: NO RESULT — ACCOUNT BILLING REFUSAL (not triggered)

Unchanged. The workflow is `.github/workflows/ci.yml` by manual dispatch. **Limitation, preserved:** it runs lint, provenance, the unit tests, the infrastructure self-tests and the PE-1.1 to PE-1.4 regression, synthesis-smoke and quick formal sets; **it does not reproduce any PE-2 formal ledger or any PE-2 simulation baseline.** A passing run would answer AC-38 / AC-81 for the repository state and nothing about the PE-2 evidence. No revision is proposed for release here; the head of this submission is given in the closing message. Nothing is triggered before billing restoration and the owner's explicit authorization of a revision and workflow.

## 5. The historical record-test modification: exact diff and rationale

File: `tests/unit/test_pe2_final_feasibility.py`, a record test added with the final feasibility evidence (docs/169, commit `65e5e26`). Changed once, in commit `45d0d81`. No other historical test, and no historical evidence (ledger, manifest, result file, document body), was modified.

```diff
@@ -13,7 +13,7 @@ def test_earlier_records_and_protected_sources_are_unchanged():
     assert git("diff", "--stat", "a207b9a", "--", *keep).strip() == ""
     old = git("show", "a207b9a:docs/101_pe2_inherited_obligations.md"); now = open(R("docs", "101_pe2_inherited_obligations.md")).read()
-    assert now.startswith(old.rstrip("\n")) and "## 11." in now[len(old.rstrip("\n")):] and "| **new: IO-K** |" in now and "CLOSED" not in now[len(old.rstrip("\n")):].replace("NOT CLOSED", "")
+    assert now.startswith(old.rstrip("\n")) and "## 11." in now[len(old.rstrip("\n")):] and "| **new: IO-K** |" in now and "CLOSED" not in now[len(old.rstrip("\n")):].split("\n## 14.")[0].replace("NOT CLOSED", "")      # sections 11 to 13 close nothing; section 14 records the closures the owner authorized in docs/180 (S1-F; the AE-14 software component)
```

| question | answer |
|---|---|
| what the assertion protected | four things: (1) the listed earlier records and protected sources are byte-identical to commit `a207b9a` (the line above it; untouched); (2) the register as it stood at `a207b9a` is an unmodified PREFIX of today's register (append-only); (3) section 11 and the IO-K row exist; (4) nothing appended after section 10 contains the word "CLOSED" other than in "NOT CLOSED" |
| why (4) existed | when it was written, no obligation could be closed by the implementer: every appended section had to say so. It guarded against a status being upgraded by an edit of the register |
| why it had to change | the owner authorized two closures in docs/180 (S1-F, conditional on the review; the AE-14 software component). Recording them truthfully in section 14 makes (4) false as written. The alternatives were worse: not recording the closures in the register, or wording them to dodge a string match |
| what changed | only the SCOPE of (4): it now applies to the appended text up to the start of section 14, that is to sections 11, 12 and 13, which are the sections that existed under the "nothing may be closed" regime. (1), (2) and (3) are unchanged |
| is the original protection kept | **yes for the text it was written about:** sections 11 to 13 still may not contain a closure, and by (2) the register up to section 10 still cannot be edited at all |
| what the change gave up, and how it is covered | from section 14 on, the old test no longer objects to the word "CLOSED". That gap is covered by a NEW check added with this submission (`tests/unit/test_pe2_contract_review_record.py`): the register at `9daae88` (sections 1 to 14) is an unmodified prefix of today's; sections 11 to 13 contain no closure; and in the text from section 14 on, every row whose status contains "CLOSED" is one of the two obligations the owner closed (S1-F; AE-14 with its software component), any other occurrence fails. So an unauthorized closure in any later section is still caught, and the authorized ones are named explicitly instead of being exempted wholesale |
| was any evidence altered to make a test pass | no. The test was changed to match an owner decision; the register records that decision; the earlier sections and all results are byte-identical |

### 5.1 A second record-test failure, caused by the previous submission and found now

| | |
|---|---|
| what | `tests/unit/test_pe2_final_residue_record.py::test_earlier_records_engine_and_contract_are_untouched` (added with docs/179) requires `docs/171_pe2_final_targeted_formal_activity.md` to be byte-identical to its state at `fe81ec6`. The previous submission (`45d0d81`) APPENDED a dated erratum pointer to docs/171. The test compares the COMMITTED state, so it began to fail at `45d0d81` |
| why it was not reported | the implementer ran the unit tests before committing, when the committed docs/171 was still unchanged, and reported "260 passed". **At `45d0d81` and `9daae88` the suite in fact had one failing record test. The statement in docs/186 and in the closing message of that submission was wrong for the committed state** |
| what is done | **the historical test is NOT modified. docs/171 is restored byte-identical to `fe81ec6`** (the appended pointer is removed). The erratum E-TW itself is unaffected: it is recorded in docs/182 section 1, docs/188, the register sections 14 and 15, and the pointer appended to docs/176 (which no test protects against appending) |
| the one test line that changes | the implementer's OWN test of the previous submission, `tests/unit/test_pe2_contract_design_record.py`, asserted that both docs/171 and docs/176 end with the erratum pointer. It now asserts the pointer on docs/176 and its ABSENCE from docs/171 |

```diff
-    for p in ("docs/171_pe2_final_targeted_formal_activity.md", "docs/176_pe2_final_formal_residue.md"):
-        assert "Erratum E-TW" in rd(p).rstrip().splitlines()[-1]
+    assert "Erratum E-TW" in rd("docs/176_pe2_final_formal_residue.md").rstrip().splitlines()[-1]
+    assert "Erratum E-TW" not in rd("docs/171_pe2_final_targeted_formal_activity.md")      # docs/171 is kept byte-identical to its original (test_pe2_final_residue_record); its erratum is in docs/182 section 1 and docs/188
```

| | |
|---|---|
| does this preserve the regression protection | yes: the older test's requirement (docs/171 untouched) is met again and is now also asserted from the other side; nothing that protects evidence was loosened |
| practice changed | the unit tests are run again AFTER the commit, on the committed state, before the push; the result is in the closing message |
| docs/182 section 1 and docs/186 section 4 | say that a pointer was appended to docs/171; that is no longer true and is corrected by this section. docs/182's appended pointer and docs/101 section 14's wording are not otherwise changed |

## 6. Accounting

| | |
|---|---|
| executed | nothing (no solver, simulation, synthesis, STA, numerical, model, DSE) |
| files added | docs/187 to docs/193; `tests/unit/test_pe2_contract_review_record.py` (text and git-read checks only) |
| files changed | `README.md` (status sentence, index); `docs/101` (section 15 appended); one dated pointer appended to each of docs/182, docs/183, docs/184, docs/185; `docs/171` RESTORED to its original bytes (section 5.1); `tests/unit/test_pe2_contract_design_record.py` (one assertion, section 5.1) |
| not changed | `rtl/`, `formal/`, `tools/`, `model/`, `results/`, `spec/`, `config/`, the contract documents docs/60, 112, 114, 115, 125, 128, 129; every other earlier document body; `tests/unit/test_pe2_final_feasibility.py` (not touched again); the tag; `aix-arch` |
| unit tests | `tests/unit` run WITHOUT `test_vinfra.py`, `test_pe2_s21_cone.py`, `test_pe1_4_closure.py` (they invoke yosys or a solver; no execution is authorized); result in the closing message |
| open reading, not done | a parameter-by-parameter comparison of each recorded simulation run's resolved configuration with the candidate file (docs/189 section 4); it needs no execution, only reading of existing manifests and runner files |

## 7. Decisions requested at the joint review

1. Manager port and deciding party (docs/190 section 1); with it the reset alternative (section 5) and the upstream cleanup duty.
2. Several commands per entry (MC-1 to MC-3), reference sharing (RS-1 to RS-3), context invalidation (CI-1 to CI-3).
3. The arena mapping to examine (n, r), the command-interface gap G-1, and the SPLIT admission alternative (docs/191).
4. The owners of the issuer guarantees behind aliasing paths AL-3, AL-5, AL-8, AL-11; IO-G.
5. Stage 3 prerequisites P-1, P-2, P-5; whether writing the Stage 3 stage contract (P-5) is authorized ahead of P-1 and P-2.
6. The configuration-provenance requirement (docs/189) and whether its implementation is authorized; the TW = 10 plan (docs/188 section 4) for the first formal budget.
7. CI: billing, then the revision and workflow.
