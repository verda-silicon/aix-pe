# 136. PE-2 Stage 1 review: submission

> Status: SUBMISSION for the owner's Stage 1 review (decision: docs/131). **Stopped at the Stage 1 review. Stage 2 is not started** and is not released. Architecture A remains normative; Architecture B remains a recommended architecture-level proposal, not an approved numerical contract. PE-1.5 stays at CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN; the tag `pe1_5-conditional-closure` is at `be36f63`; production defaults and normative contracts are unchanged; `aix-arch` was not written to (requirement source: its `main` at `279919eb`).

## 0. Result in one paragraph

The verification infrastructure exists and is self-tested. The Stage 1 baseline ran inside its budgets on the pinned, unmodified engine: **44 of 44 preregistered simulation runs pass** (bit-identical to the reference model; 8 x 8 to 64 x 64). **The preregistered formal criterion is NOT met:** both bounded checks at their preregistered depths (20 cycles from reset; 16 cycles with reset free) and the induction reached the 3,600 s limit. The same 16 interface assertions ARE established at the contingency depths recorded before execution (12 cycles from reset; 10 cycles with reset free), at R = C = 4, KMAX = 4, with covers showing those bounds contain completed FULL and SPLIT jobs, backpressure, a mode change and a reset in mid job. That is bounded evidence on a reduced instance, not a proof. Stage 1 is submitted with HF-1 open, not as a pass.

## 1. What the review asked for

| item (docs/131 item 12) | where | state |
|---|---|---|
| infrastructure readiness report | section 2; docs/132 section 1; `tools/vinfra.py`; `tests/unit/test_vinfra.py` | ready, with the limits of section 2 |
| exact baseline source and configuration manifests | docs/133 section 2; `results/pe2_s1/manifests/` (one per run: sha256 of every source, configuration, command, tool versions, snapshot revision and cleanliness) | complete: every ledger entry has its manifest |
| numerical and protocol compatibility evidence | docs/133 section 3 | 44 of 44 PASS; hashes of events and of per-cycle state recorded as the identity baseline |
| formal results and assumptions | docs/133 section 4; harness `formal/pe2_s1/mxs_fv.sv` | bounded only; three assumptions, each with provenance; HF-1 not met |
| failed runs and limitations | section 3 | preserved |
| Docker and CI status | section 4 | NO CI RESULT; Docker validation not performed |
| budget accounting | section 5; docs/133 section 1 | inside every budget |
| Stage 2 preregistration and physical-feasibility methodology | docs/134 | written for review; nothing run |
| architecture handoff status | section 6; docs/126 part IV; docs/125 amendment | prepared; NOT delivered into `aix-arch` |
| real-tensor source and budget proposal | docs/135 | written for review; nothing downloaded or run |

## 2. Infrastructure readiness

| capability (docs/131 item 3) | implementation | self-test |
|---|---|---|
| immutable source snapshot | read-only worktree of the tag at `build/pin_pe1_5`; every manifest records revision and cleanliness; a dirty snapshot refuses the run | yes |
| source and configuration manifests | automatic, one per run, keyed by content | yes |
| expected and elaborated property counts | the elaborated design's assertions, assumptions and covers are listed by name and compared with the declared counts; a mismatch refuses the check | yes |
| formal-block activation | a check whose formal block elaborates to nothing is reported FORMAL BLOCK INACTIVE | yes |
| assumption provenance | every elaborated assumption must be declared with its source; an undeclared one refuses the check | yes |
| non-vacuity | cover mode; a deliberately false canary that must be found | yes |
| run ledger | append-only; a `planned` line with the reserved cost BEFORE the run and a `result` line after; budgets enforced before a run starts | yes |
| failed and incomplete runs | never removed; a planned line without result counts at its full reserve; a timed-out check cannot be planned again | yes |
| reproducible commands | in each manifest; docs/133 section 5 | - |
| stage acceptance report | generated from the ledger (`tools/pe2_s1_report.py`); a unit test fails if the document differs from the records | yes |
| Docker and CI prerequisites | a CI job `verification-infrastructure` runs the self-tests; see section 4 | NOT exercised: CI refuses to run |

Limits of the infrastructure itself: its self-tests use a toy module; it was exercised on one real design (Stage 1); three defects were found and fixed during Stage 1 (docs/133 section 4.4), one of which (solver output not stored) cost evidence that had to be replaced by contingency checks. The synthesis side (matched-pair manifests for Stage 2) is specified in docs/134 and NOT built or tested, because no synthesis was authorized.

## 3. Failed runs, deviations and limitations

| what | detail |
|---|---|
| formal `f1_bmc` (bounded, 20 cycles from reset) | TIMEOUT at 3,600 s. Not rerun |
| formal `f4_reset_bmc` (bounded, 16 cycles, reset free) | TIMEOUT at 3,600 s. Not rerun |
| formal `f6_induction` (k = 8) | TIMEOUT at 3,600 s. Not rerun. No unbounded result exists |
| development simulation `two_tiles`, first attempt | ERROR: defect of the runner (missing build directory). Fixed; counted |
| contingency checks | four, recorded in docs/132 additions 1 and 2 BEFORE they ran (after the first timeout was known): weaker claims at shallower bounds, the same properties and assumptions. All four established. They do not replace HF-1 |
| deviation from docs/129 | docs/129 planned an engine copy (ENG-R) for Stage 1. None was created: the decision says "do not modify functional engine RTL", and the baseline is more useful on the exact pinned files. Recorded in docs/132 before execution |
| formal scope | job control only: operand write ports tied off, operand data arbitrary; no numerical property; one reduced size |
| simulation scope | one seed per run; the bench's own sequencing of loads and starts is an environmental assumption (a future sequencer must reproduce it); 32 x 32 not run; equality with the project's own reference model says nothing about numerical quality |
| not evidence for | partition-local abort or flush (docs/131 item 8); any behaviour of Architecture B; W = 56; physical frequency; AC-76 |

## 4. Docker and CI

**CI: NO CI RESULT.** Every job of the runs for the Stage 1 commits ended in about 3 s with the hosting service's refusal ("recent account payments have failed or your spending limit needs to be increased"). The new job `verification-infrastructure` therefore never ran in CI. AC-38 and AC-81 remain without a CI result. This is an account matter only the owner can resolve.

**Docker: validation NOT performed.** A Docker daemon was observed running on this machine (it was not started by this work). The established Docker obligation is the PE-1.5 regression under the CI simulator version, which is design simulation outside the Stage 1 and infrastructure allocations ("no additional design simulation ... under the infrastructure allocation"), so it was not run. Reported as a blocker of the Docker gate, per item 3; a decision is requested in section 8.

## 5. Budget accounting

| budget | authorized | used | remaining |
|---|---|---|---|
| Stage 1 simulation runs | 64 | 46 (44 study, 2 development) | 18, not carried over |
| Stage 1 solver time | 28,800 s; 3,600 s per check | 12,235 s over 11 checks (10,800 s in three timeouts); no check exceeded 3,600 s | 16,565 s, not carried over |
| Stage 1 synthesis | 0 | 0 | - |
| infrastructure | self-tests only | toy-module self-tests; no design run | - |
| Stage 2 (reserved, not released) | 64 / 4 h / 12 | 0 / 0 / 0 | untouched |
| Gate A, P4.1 budgets | closed | not reused | - |

## 6. Architecture handoff status

Prepared, not delivered: `aix-arch` is read-only under the current authorization and no proposed change was applied to it.

| handoff content (docs/131 item 2 and item 6) | where |
|---|---|
| product-wide accumulation semantics; proposed revised ADR | docs/126 parts I to III; docs/125 |
| numerical quality on representative real tensors | open: evidence so far is synthetic (P4.1); plan in docs/127, sources and budget in docs/135 |
| metadata producer responsibilities; reference availability; producer-consumer overlap | docs/126; open as a contract (entry gate before integrated B implementation) |
| static and runtime reference requirements | docs/125 (static exact; runtime 0 to 1 bit slack as targets) |
| numerical SAFETY against numerical QUALITY; normative against diagnostic slack limit | docs/125 amendment; docs/126 part IV table. Presented as a question for the architecture level; no diagnostic mode was introduced and no policy finalized |
| late-detected invalid product | NUM-V in docs/125: no result is observable as committed before every invalidating check of its product has completed |
| physical-feasibility evidence | none yet: it is Stage 2's subject (docs/134); the existing flow gives generic logic depth, not frequency |
| compiler and system-level implications | docs/126 part IV (listed, not analysed in depth: outside this repository's authority) |

Entry gates as decided (docs/129 section 4, amended): OB-8 at the Stage 7 entry; OB-2 / OB-3 review before Stage 7; C1 to C3 relative to explicit issuer assumptions before Stage 7, proof of issuer guarantees as Stage 7 acceptance; AC-70 before the scheduler contract; external-service contract and metadata producer contract before the dependent integrated work. None of these gates is met today.

## 7. Stage 2 and real tensors (for review; nothing run)

- docs/134: W = 48 against 56 at S = 24 on the unmodified sources (W is already a parameter; no B semantics); the 44 Stage 1 runs repeated at W = 56 with identical-result expectation where the window does not matter, plus edge runs; matched generic synthesis at single cell, 8 x 8, 16 x 16, 64 x 64. The flow has no technology-mapped timing: results will be stated as logic depth and cell area in the generic library, NOT as frequency, and not as closure of AC-76. Whether the owner's 5 % / 10 % frequency targets can be judged at all with this flow is a question raised there.
- docs/135: three families within the owner's limits; licences, sizes and several facts are marked "to confirm" because no hosting page was contacted. Long-K classes beyond the 8B-class layers are not covered by the proposed sources.

## 8. Decisions requested

1. Stage 1: accept the baseline with the formal evidence as it is (bounded, reduced size, HF-1 not met), or require an inductive proof of the interface guarantees (new preregistration and budget) before it counts as the baseline for later stages.
2. Stage 2: release or not, on docs/134; and whether generic logic depth is an acceptable basis for the frequency targets, or a technology flow must come first.
3. Docker: authorize the PE-1.5 regression in the CI simulator version on the running daemon, or leave the gate open.
4. CI: the billing refusal.
5. Real tensors: the sources, licence acceptance (one family is gated), storage and compute of docs/135.
6. Architecture handoff: who delivers docs/126 into `aix-arch`, and the slack-limit question (normative or diagnostic).

Nothing further is running. Stage 2 is not started.
