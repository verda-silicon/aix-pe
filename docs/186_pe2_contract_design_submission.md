# 186. PE-2 final formal disposition and contract design: submission for the joint contract review

> Status: **SUBMISSION; STOPPED FOR JOINT CONTRACT REVIEW** (owner, docs/180 item 10). Everything in it is documentation or a read-only review. **Executed since `fe85565`: 0 solver-seconds, 0 RTL simulations, 0 synthesis or STA runs, 0 numerical executions, 0 model runs, no DSE.** No functional RTL, harness, tool, ledger, manifest, contract document, production default or earlier result was changed (two earlier documents received an appended dated pointer; the register received section 14). Stage 3 is not started. Architecture B is not adopted. `aix-arch` was read with `git show` at `b8954259d87acd74c7bde61538b438d237998406` and not modified. The tag `pe1_5-conditional-closure` (`be36f63`) is unaltered. CI was not triggered.

## 1. What is submitted

| owner's item (docs/180) | document | one-line result |
|---|---|---|
| 1, 2 independent static review | docs/181 | two reports, verbatim. A (Stage 1 correspondence): no material defect, original acceptance scope covered. B (job-length composition): no defect in the composition; the records labelled "candidate parameters" ran at TW = 8, the candidate has TW = 10 |
| 1 to 5 final formal dispositions | docs/182 | erratum E-TW; **S1-F CLOSED** by composition; **the 4 x 4 / 16 x 16 / 64 x 64 compositional statement NOT recorded**; AE-14 PARTIAL with AE-14-S closed; Stage 2 research complete; B56/S24 the design direction |
| 6 unified contract amendment | docs/183 | PROPOSED; twelve subjects of the owner's list in sections 1 to 9; validity (V), guarantees owed to the PE (G) and quality (Q) kept apart; nothing frozen; no contract document edited |
| 7 memory-ownership assessment | docs/184 | whole-band and reusable-arena shapes are inside the approved contract, fine-grained suballocation is outside it; derived entry and byte counts for PE-local cases; nothing selected |
| 8 Stage 3 entry gates and dependency matrix | docs/185 | Stage 3 cannot be entered today: four entry gates NOT MET, two of them joint; every inherited obligation placed with its unchanged deadline |
| 9 CI | section 5 below | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered |
| record of the decision; register | docs/180; docs/101 section 14 | - |

## 2. The one thing the owner did not expect: erratum E-TW

The formal results of docs/171 and docs/176 called "candidate parameters" were run with the engine's tag width at 8, the default of `mx_stream`. The candidate configuration sets TW = 10. Every other engine parameter matches the candidate. The independent reviewer found it; the implementer confirmed it; it is the implementer's labelling error from docs/171 onward (docs/182 section 1).

| consequence | |
|---|---|
| Stage 1 closure | not affected: the closed scope is the original harness's own configuration (TW = 4, correctly labelled) |
| the 64 x 64 job-length invariant | not affected: it does not depend on TW (verified by the reviewer on the built model) |
| the compositional equivalence statement | premises P1 and P4 are on record at TW = 8 only, at all three sizes. **The statement the owner authorized "subject to successful review" was therefore not entered.** Options (i) to (iii) in docs/182 section 3 |
| the owner's earlier 4 x 4 / 16 x 16 disposition (docs/175) | made on documents with the wrong label; put back to the owner |
| `aix-arch` | docs/94 there (at `7e686a5a`) records "candidate-parameter formal results" from docs/171 and inherits the label. Not modified from here; reported for the architecture owner |
| repair | none started; no check rerun; no budget exists |

## 3. Points in the proposed amendment that are new, not restatements

| clause (docs/183) | what is new | why |
|---|---|---|
| PA-C4 (b) | a context's identity is valid only while the PE has continuously held the authorization of its source region | (entry, generation, range) recurs with different data once a ring reuses an entry 16 times, which happens inside one long product |
| PA-R13 | no clause relies on generation equality for reference identity; an arena generation identifies a refill, not a tensor state | IO-G; stays open, no width selected |
| PA-R8 (b) | a stale reference set that still bounds the data gives a VALID product the PE cannot distinguish | excluded only by an issuer guarantee; stated instead of hidden |
| PA-O1 to PA-O6 | refusal, normal completion, fault, abort, retirement, reset for every cause, not only K extents; reset frees PE-local storage only | generalizes IOK-7; separates the PE's reset from the L1's region lifetime |
| PA-U3, PA-U4, PA-U5 | proposed resolutions of the three open readings (manager port; several commands naming one entry; reference source inside an operand region) | recorded as unresolved in docs/167 and `aix-arch` docs/92 section 9; each is for the joint review, PA-U3 with its alternative |
| PA-K9 | the whole shape contract (m, n as well as k) is admission's | the engine proofs assume more than "k <= KMAX" (review B F-5) |
| PA-V1 to PA-V6 | the full-range W = 56 converter requirement against an independent specification | AE-1's content; the Stage 2 result is differential on 2^48 of 2^56 inputs |

## 4. Accounting

| | |
|---|---|
| solver, simulation, synthesis, STA, numerical, model, DSE | none |
| independent review | two reviewer agents, read-only; they ran no project tool; they read committed files, ledgers and already-built artifacts under `build/` |
| files added | docs/180 to docs/186; `tests/unit/test_pe2_contract_design_record.py` (text checks of these documents only) |
| files changed | `tests/unit/test_pe2_final_feasibility.py` (one assertion: "the register closes nothing after section 10" now applies to sections 11 to 13 only, because section 14 records the closures the owner authorized; nothing else in it changed); `README.md` (status sentence, index); `docs/101` (section 14 appended); `docs/171`, `docs/176` (one dated pointer appended to each; nothing above it changed) |
| not changed | `rtl/`, `formal/`, `tools/`, `model/`, `results/`, `spec/`, `config/`, docs/60, 112, 114, 115, 125, 128, 129 and every other earlier document; the tag; `aix-arch` |
| unit tests | `tests/unit` 260 passed, run WITHOUT `test_vinfra.py`, `test_pe2_s21_cone.py` and `test_pe1_4_closure.py`: those three invoke yosys or a solver and were not run, since no execution is authorized |
| budgets | none released; all unused remainders expired (docs/182 section 5) |

## 5. CI: NO RESULT — ACCOUNT BILLING REFUSAL (not triggered)

Proposed workflow: `.github/workflows/ci.yml` (name `ci`), manual dispatch (`workflow_dispatch`) on `main`, input `target_scale` = false. Every commit since the refusal, this submission's included, carries `[skip ci]`.

**Why `e47d0d5` was named (docs/179).** It is the last commit that changed anything the workflow executes or checks at the end of the formal work: it added the final results text, the record test and the register section. The following commit `fe85565` changed one line of docs/179 (the hash itself). At the time, `e47d0d5` was therefore the newest revision whose TESTED content was final.

**Whether it covers the required candidate evidence: only in part, and less than the name "candidate revision" suggests.**

| question | answer |
|---|---|
| what the workflow runs | lint, provenance, the unit tests (`tests/unit`, which include the record tests of the PE-2 documents and the text-editing tests of `tools/pe2_fr.py`), the verification-infrastructure self-tests on a toy module, the PE-1.1 to PE-1.4 protocol, integration, regression, synthesis-smoke and quick formal sets |
| what it would answer | AC-38 / AC-81: a CI result for the repository state, which has not existed since the refusal |
| **what it does NOT run** | **none of the PE-2 Stage 1 or Stage 2 evidence:** not the 44 + 52 engine simulation runs, not any PE-2 formal ledger (`pe2_s1`, `pe2_s2`, `pe2_pd`, `pe2_fc`, `pe2_fr`), not the mapped-timing study, not the numerical regressions. Those exist as committed ledgers, manifests and result files produced locally; the workflow checks at most that documents and record tests agree with them. A green run would not reproduce a single candidate-size proof |
| is `e47d0d5` still the right revision | **no longer the newest.** This submission adds documents, one appended register section and one record test after it. If the purpose is AC-38 / AC-81 for the state the owner reviews, the revision to release is the head commit of this submission (reported in the closing message and in the following line once it exists); `e47d0d5` remains valid only as "the state at the end of the formal work" |
| the erratum | E-TW also means that no revision carries formal evidence at the candidate's tag width; CI would not change that |

Head revision of this submission: `45d0d81` (branch `main`). The commit that records this line changes only this line.

Condition unchanged: billing restoration confirmed AND the owner's explicit release of a named revision and workflow. Until then nothing is triggered.

## 6. Decisions requested

1. **E-TW and the compositional statement** (docs/182 section 3): (i) record it with the validated domain written out and TW = 8 named, (ii) authorize a bounded re-establishment of the TW-dependent records at TW = 10, or (iii) leave it unrecorded; and whether the 4 x 4 / 16 x 16 disposition of docs/175 stands as worded.
2. **S1-F closure**: recorded under the standing instruction. Whether reviewer agents of the author's model family satisfy "independent", or a human or differently sourced review is required (the closure is then to be read as subject to it).
3. **The proposed amendment** (docs/183), for the joint review; in particular the class V clauses of sections 1 to 3, 6 and 9, the manager port (PA-U3) and the joint items J-1 to J-11.
4. **Memory ownership** (docs/184): which shape the joint review examines first; the SPLIT case with two unrelated long streams, which has no entry margin.
5. **Stage 3 readiness** (docs/185): the reading of IO-K in isolated stages (named harness assumption, or a checked admission stub already in Stage 3); the proposed placements listed in its section 4.
6. **CI**: billing, then the revision and workflow to release.
7. Still open and untouched: T-1 and AC-76; AE-1; AR-1; OB-2 / OB-3 composition review; AC-70 amendment; OB-8; C1 to C3.
