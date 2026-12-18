# 202. PE-2 joint contract review: submission

> Status: **SUBMISSION; STOPPED FOR JOINT REVIEW** (owner, docs/194 item 11). Documentation only. **Executed since `d71bea0`: no RTL implementation, 0 simulations, 0 solver-seconds, 0 synthesis or STA runs, 0 numerical experiments, no DSE, no tooling implementation.** No RTL, harness, tool, ledger, manifest, contract document, production default or historical evidence was changed; no earlier document was edited or appended to (the register received section 16; the README its status sentence and index). Stage 3 is NOT STARTED. Architecture B is not adopted. `aix-arch` was not modified and not re-read (earlier reading at `b8954259`). The tag `pe1_5-conditional-closure` (`be36f63`) is unaltered. CI was not triggered.

## 1. What is submitted

| the owner's stop condition (docs/194 item 11) | document | one-line content |
|---|---|---|
| manager-authority reconciliation | docs/195 | the selected direction is alternative MP-2; three material points remain (K-1 proposed texts to revise, K-2 who issues REFILL and DRAIN, K-3 a release requirement no hardware enforces); reset cleanup, quiescence and recovery by party |
| revised contract clauses | docs/196 | revision 1 of eleven clauses of docs/183, seven new clauses, the arena clauses; the standing of every docs/183 clause |
| shared-authorization interface proposal | docs/197 | region reference (entry, generation) separate from the logical descriptor (range, role); no ACQUIRE per descriptor; ten semantic requirements; no encoding |
| analytical arena schedule | docs/198 | six quantities kept apart; all four stages at one block per 128 cycles with zero slack; when two-block arenas help; what ring depth does and does not do |
| eleven-path responsibility matrix | docs/199 | per path: producer guarantee, consumer enforcement, lifetimes, retirement condition, reset and fault, owner, obligation and deadline; by party |
| Stage 3 stage contract and budget proposal | docs/200 | isolated engine; deliverables D-1 to D-4; named assumptions; invalid-input coverage; budgets |
| configuration-provenance work-package proposal | docs/201 | components C-0 to C-8, nine self-tests, six work packages with limits |
| record of the decision; register | docs/194; docs/101 section 16 | - |

## 2. Formal dispositions (unchanged; restated at the owner's instruction)

Stage 1 formal obligation: CLOSED within its original configuration scope. Conditional compositional equivalence: established at 4x4, 16x16 and 64x64 WITH TW=8 under stated assumptions and validated domains. **TW=10 candidate equivalence: NOT ESTABLISHED.** Simulation evidence is at TW = 10 (the bench's parameter, by reading); formal evidence is at TW = 8: the two are kept distinct and neither is cited for the other. The 13 structural and 8 solver checks of docs/188 section 4 are the accepted planning baseline of a future targeted campaign, subject to preregistration and explicit budget release, after the provenance infrastructure is ready. No formal execution was made.

Unit tests recorded at the owner's instruction: 265 of 265 passed at `d71bea0`, with `test_vinfra.py`, `test_pe2_s21_cone.py` and `test_pe1_4_closure.py` excluded (they invoke yosys or a solver). docs/171 keeps its original bytes; the historical regression tests are untouched in this submission. The result for this submission's committed state is in the closing message.

## 3. What the joint review should look at first

1. **Two open points inside the selected authority direction** (docs/195 section 3): K-2, whether the system manager also issues REFILL and DRAIN (the clauses are written for "yes"; then the PE has no system-operation issuer at all, and docs/112's SOI, docs/128's EXT-P column and docs/129's stage 8 scope change); K-3, "RELEASE must not bypass outstanding consumers" is the manager's obligation, since the approved L1 never refuses a RELEASE.
2. **Readiness is the issuer's guarantee** (docs/197 SH-7): the PE does not wait for a region to be sealed; a command naming a region that is not ready faults. This is what keeps an accepted product from holding a partition for a resource the PE cannot see.
3. **The baseline has zero slack and a lead-time budget of 512 cycles** that must cover terms nobody has measured (docs/198 sections 3, 5). A deeper ring extends the lead time by one arena period per arena; it does not raise the rate.
4. **Generation-wraparound safety rests, for four of eleven paths, on unverified guarantees of the system manager, the issuer and other holders, and for the reference pairing on nothing** (docs/199 section 4).
5. **Stage 3 budgets** (docs/200 section 7): 225 simulation runs, 10,800 solver-seconds, 6 synthesis runs, contingency included; the simulation figure is above docs/129's 96 because the tied-off engine is compared on the full Stage 1 suite at two widths.
6. **Design points of the Stage 3 reference logic that no earlier document settles** (docs/200 section 5): where the legal-value check sits; how the engine knows every needed reference was written.

## 4. CI

NO RESULT — ACCOUNT BILLING REFUSAL. Not triggered. The existing `.github/workflows/ci.yml` does not reproduce any PE-2 simulation or formal evidence; a passing run would say nothing about it.

## 5. Accounting

| | |
|---|---|
| executed | nothing |
| files added | docs/194 to docs/202; `tests/unit/test_pe2_joint_review_record.py` (text, arithmetic and read-only git checks) |
| files changed | `README.md`; `docs/101` (section 16 appended) |
| not changed | everything else: `rtl/`, `formal/`, `tools/`, `model/`, `results/`, `spec/`, `config/`; every earlier document, including docs/171 and the contract documents; every earlier test; the tag; `aix-arch` |

## 6. Decisions requested at the joint review

1. K-2 (REFILL and DRAIN) and whether an explicit region-quiescent indication is wanted beside the completion (docs/195 K-7).
2. Clause-level review of docs/196 and docs/197; in particular readiness as a fault, not a wait.
3. Owners and verification plans for the guarantees of the system manager and the issuer (docs/199 section 3), with IO-G.
4. Stage 3: prerequisites P-1 and P-2; the stage contract and its budgets (docs/200); the open design points of its section 5.
5. Authorization of the provenance work package (docs/201), and with it the targeted TW = 10 campaign.
6. CI: billing, then the revision and workflow.
