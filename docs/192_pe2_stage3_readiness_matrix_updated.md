# 192. PE-2: updated Stage 3 readiness matrix (entry prerequisites against first implementation deliverables)

> Status: **PLANNING DOCUMENT FOR THE JOINT CONTRACT REVIEW** (owner, docs/187 items 7 and 8). Documentation only; nothing was run. **No Stage 3 implementation is authorized by the owner's instruction or by this document.** It REPLACES section 1 and the closing summary of docs/185 and AMENDS the rows of docs/185 section 2 listed in section 4 below; the rest of docs/185 section 2 (the dependency matrix of every inherited obligation by stage) and its section 3 (joint items by stage) stand. docs/185 is not edited. Every inherited obligation and deadline is preserved: nothing is waived, closed, narrowed or re-timed, and no safety gate is satisfied by moving it later.

## 1. The correction of docs/185: a deliverable is not a gate

docs/185 listed the tied-off refined engine (its E-7) among the entry gates and counted it as "NOT MET". **That was a circular gate:** the refined engine can only be produced by Stage 3 work, so it cannot be required before Stage 3 is authorized. It is reclassified below as the stage's FIRST DELIVERABLE (D-1), which blocks the REST of the stage, not its entry. The same separation is applied to every item.

| kind | meaning | who can make it true |
|---|---|---|
| **P entry prerequisite** | must hold BEFORE the owner authorizes Stage 3; none requires any Stage 3 RTL, harness or run to exist | decisions, approvals and documents |
| **D first implementation deliverable** | produced INSIDE authorized Stage 3 work, in the stated order; each gates the steps after it inside the stage | Stage 3 work, once authorized |
| **A stage acceptance criterion** | what Stage 3 must show before it is accepted | Stage 3 work |
| **N not a Stage 3 matter** | an open obligation whose confirmed deadline lies elsewhere; Stage 3 may neither consume nor depend on it | - |

## 2. Entry prerequisites (P): what must hold before Stage 3 can be authorized

| # | prerequisite | status today | needs the architecture owner? |
|---|---|---|---|
| P-1 | **numerical architecture:** normative adoption of Architecture B, OR the owner's explicit authorization of Stage 3 as isolated, reversible design work ahead of adoption (the form used for Stage 2). B56/S24 is the selected design direction only | **NOT MET** | JOINT |
| P-2 | **contract:** the clauses Stage 3 implements are approved at clause level: docs/183 sections 0 to 3 (conventions; K extents; product lifecycle for one job; reference consumption, validity, missing / invalid handling, late invalidation, lifetime in the engine), section 6 (outcome classes as far as an isolated engine shows them) and section 9 PA-V7 (single-job converter compatibility). docs/183 is accepted for joint clause-level review, NOT approved | **NOT MET** (under review) | JOINT for section 3 and the class G clauses |
| P-3 | **reference consumer contract and metadata assumptions:** references are HARNESS INPUTS; the working representation (value range, vector length, axis) is stated as an assumption and frozen nowhere; no producer is assumed | PROPOSED in docs/183 section 3; approved with P-2 | JOINT |
| P-4 | **the IO-K reading for isolated stages: DECIDED by the owner (docs/187 item 7).** An explicit, NAMED legal-K harness assumption, subject to the approved stage contract; no full command-admission implementation solely for isolated engine proofs; illegal-input tests are NOT excluded where the stage contract requires them; IO-K implementation and verification stay OPEN; overflow-safe admission enforcement and its verification stay mandatory at the integrated-stage deadline | **MET as a decision.** Its application is part of P-5 | no |
| P-5 | **Stage 3 stage contract and preregistration, approved, with its own budget:** scope; instantiated-module list; the isolation demonstration (owner's rule, docs/129 section 4: the list is necessary, not sufficient); every environmental assumption by name, among them the legal-shape assumption (k, m and n: docs/183 PA-K2, PA-K9) and the reference-format assumption; which illegal-input tests are in scope and how they are driven (section 5); proof and simulation matrix; limits; acceptance; stop conditions; the order of deliverables of section 3 | **NOT MET: not written.** Writing it is documentation and could be authorized separately from the stage itself; no budget exists | no |
| P-6 | **configuration provenance:** the campaign's configuration is resolved from the candidate file and labelled by rule (docs/189 CP-1 to CP-5); in particular the tag width | PROPOSED (docs/189); not implemented. **Proposed as a prerequisite of the first Stage 3 campaign, not of the authorization:** the infrastructure change is itself work that needs authorization | no |
| P-7 | **baselines the stage is checked against:** Stage 1 simulation baseline accepted (44 of 44); Stage 2 differential baseline accepted (52 of 52); S1-F CLOSED in its original scope; conditional compositional equivalence W = 48 / W = 56 at three sizes WITH TW = 8 (docs/188). TW = 10 candidate equivalence NOT ESTABLISHED | **MET WITHIN SCOPE**, with the limits of docs/188 | no |
| P-8 | **verification infrastructure:** snapshots, manifests, ledgers, property-count audits, nonvacuity conventions in use since Stage 1 | **MET WITHIN SCOPE**; P-6 and the review findings on caches and manifests (docs/189 CP-6, CP-7) are improvements still to be made | no |
| P-9 | **software reference:** pe2-n2.0 is the checker; AE-14 PARTIAL with its software component closed | **MET WITHIN SCOPE** | no |

**Readiness: Stage 3 cannot be authorized as implementation today. Three prerequisites are NOT MET: P-1, P-2 (with P-3), P-5.** Two of them are joint. None of the three requires anything Stage 3 would build. P-6 is proposed to bind before the first campaign. CI (NO RESULT — ACCOUNT BILLING REFUSAL) and Docker are not Stage 3 prerequisites under the confirmed milestones; Stage 3 results would be labelled NO CI RESULT.

## 3. First implementation deliverables (D), in order, once Stage 3 is authorized

| # | deliverable | gates | source |
|---|---|---|---|
| **D-1** | **the refined engine ENG-R beside the unmodified `mx_stream`,** with every refinement input tied off: cycle- and bit-identical to `mx_stream` on the Stage 1 suites at 8 x 8, 16 x 16 and 64 x 64; control equivalence at reduced size established or the first differing signal named (ENG-C1 / ENG-V1 for the tied-off copy). `mx_stream` stays unmodified and the default | every later step of Stage 3: no reference logic is accepted before D-1 | docs/129 stage 1 scope, moved by docs/131 to "the stage that first changes the engine"; previously mis-listed as gate E-7 |
| D-2 | the isolation harness with its named assumptions (legal shape; reference format) and the recorded resolved configuration (P-6) | D-3 onward | P-4, P-5 |
| D-3 | reference registers, deficit multiplexers, launch check, `prod_err`, for one job per product | A-1 to A-6 | docs/114 D3, D5; docs/183 section 3 |
| D-4 | the feed-path structural attribution, reported with no pass threshold, as an input to AC-76 | - | docs/129 section 2 |

## 4. Stage 3 acceptance (A), and what stays outside (N)

| # | acceptance criterion | source |
|---|---|---|
| A-1 | references equal to the block maxima reproduce the Stage 2 result bit for bit (ENG-C1 with references) | docs/183 PA-P6 |
| A-2 | ENG-V5: no element above its reference reaches a cell; no saturated or wrapped deficit for an accepted block (AE-2) | docs/183 PA-R4, PA-R5 |
| A-3 | ENG-V6: references stable while a product is live | docs/183 PA-R2 |
| A-4 | invalid-format, wrong-length, missing and underestimated references end in the defined outcome with no result (the one-job part of AE-3 / NUM-V; the carried AE-14 case of a wrong-length reference vector, against pe2-n2.0) | docs/183 PA-R6, PA-R7, PA-R9, PA-R10; docs/182 section 4 |
| A-5 | a reference t bits high gives the software reference's result | docs/129 stage 3 |
| A-6 | every proof states the legal-shape assumption by name and is reported as conditional on IO-K; the illegal-input tests the stage contract requires are run and reported (section 5) | docs/187 item 7 |

| N: open, with its confirmed deadline unchanged | deadline |
|---|---|
| OB-2, OB-3 (independent composition review); OB-8; C1 to C3; AC-70 (before the Stage 7 contract is finalized); IO-G; the producer contract (before integrated Architecture B) | entry of Stage 7 |
| **IO-K implementation and verification (IOK-9: exhaustive refusal, unchanged shape to `start`, overflow-safe comparisons, distinguishable outcomes)** | the integrated stage that adds admission: Stage 7 at the latest. The engine-side `ksum` barrier: Stage 4 |
| AE-1 full-range W = 56 converter | Stage 5, separate plan and budget |
| TW = 10 candidate equivalence (docs/188 section 4) | the first authorized applicable formal budget; **proposed to be attached to the first Stage 3 formal campaign**, since ENG-R will be instantiated at the candidate's parameters. Not a Stage 3 prerequisite |
| T-1 target technology, AC-76, AC-75 | before the PE-2 physical feasibility review |
| AR-1; ownership alternative; manager port; arena clauses (docs/190, docs/191) | joint review; Stage 7 and 8 contracts |
| AC-38 / AC-81 (CI), AC-73, AC-57, AC-79, AC-80, C5, C6, C7, top level; AE-5 to AE-13, AE-15; CF-1 to CF-11 | as docs/185 section 2 |

**Amendments to docs/185 section 2 (the stage dependency matrix), and only these:**

| row of docs/185 | change |
|---|---|
| IO-K | the reading is no longer a proposal: stages 3 to 6 carry a NAMED harness assumption by the owner's decision; "A" at Stage 7 unchanged; illegal-input tests may be required by a stage contract in stages 3 to 6 |
| AE-4 | status is now: conditional compositional equivalence at 4 x 4, 16 x 16 and 64 x 64 WITH TW = 8; TW = 10 NOT ESTABLISHED (docs/188) |
| new row: configuration provenance (docs/189) | E for the first campaign of every stage from Stage 3 on (PROPOSED) |
| new row: arena clauses RA-1 to RA-9 (docs/191), alternatives of docs/190 | E for the Stage 7 contract (the sequencer names regions); A at Stages 7 and 8; JOINT |
| docs/185 E-7 | reclassified: deliverable D-1 of Stage 3, not an entry gate |
| docs/185 section 4, "proposed placements" | the IO-K item leaves the list (decided); D-1's ordering stays a proposal for the stage contract |

## 5. IO-K in an isolated stage: what the named assumption does and does not cover

| | |
|---|---|
| the assumption | one named assumption in the harness: at every `start`, 1 <= k <= KMAX, 1 <= m <= R (R / 2 in SPLIT and for partition 1), 1 <= n <= C. It is listed in the stage contract, in every manifest's assumption provenance, and beside every result that depends on it |
| what a result under it means | "holds for legal shapes". It is never reported as a property of the engine for all inputs, and never as a discharge of IO-K |
| what is not built | no command-admission implementation, table or comparator bank for the sake of the isolated proofs |
| **illegal-input tests are not excluded** | where the stage contract requires them they are driven by the harness WITHOUT the assumption, in separate, separately named runs: for Stage 3 the reference-side illegal inputs are required by acceptance A-4 (invalid format, wrong length, missing, underestimate). Illegal SHAPES (k = 0, k > KMAX, m or n out of range) presented to an engine that compares nothing with KMAX have no defined outcome today (docs/163); whether Stage 3 must characterize that behaviour as a recorded observation, with no pass criterion, is for the stage contract. Such a run is a test of what the engine does, never evidence that illegal shapes are safe |
| what stays mandatory later | IOK-1 to IOK-9 on the integrated admission path, with overflow-safe extent validation, exhaustively over the field, by the confirmed deadline. Until then every engine proof is conditional |

## 6. Checks against the owner's rule

| check | result |
|---|---|
| no prerequisite requires a Stage 3 artifact to exist | yes: P-1 to P-5, P-7 to P-9 are decisions, approvals, documents or existing records; P-6 binds the first campaign and is infrastructure, not Stage 3 RTL |
| no deliverable is listed as a prerequisite | yes: D-1 to D-4 follow authorization |
| no confirmed deadline moved | yes: section 4, table N, against docs/101 and docs/129 section 4 |
| nothing marked MET that the owner has not accepted or decided | P-4 by docs/187 item 7; P-7, P-8, P-9 within scope by docs/137, docs/149, docs/175, docs/180, docs/187 |
| Stage 3 | NOT authorized; nothing started |
