# 213. PE-2: corrected evidence-scope matrix (which configuration each body of isolated-engine evidence was made at)

> Status: **RECORD and CORRECTION OF SCOPE DESCRIPTIONS** (owner, docs/210 item 1). No result is changed, invalidated or relabelled; no earlier document, ledger or manifest is edited; the original Stage 1 formal closure (S1-F, docs/188 section 1) is NOT reopened. This document records the configuration every body of isolated-engine evidence was actually made at and keeps three things apart that earlier texts ran together under the word "candidate": **historical simulation compatibility, historical formal equivalence, and full-candidate verification.** Where an earlier document says "candidate" for a configuration that this matrix shows is not the candidate's, the earlier text stands as the record of what was said and is to be read with this matrix. Row 6 is filled from the campaign of docs/212 (results: docs/214).

## 1. The configurations

| name | TW | CARB | NBW | other engine parameters | how it is known |
|---|---|---|---|---|---|
| **candidate (C)** | 10 | 1 | 2 | R 64, C 64, KMAX 128, RW 7, CW 7, KW 8, NC 2, NCB 1, AW 128, NAW 1, SW 1, W 48, S 24, PART 1 | the candidate file through the parameter map; **all seventeen read back EQUAL from an elaboration** (docs/211 pass 10) |
| **historical simulation (H)** | 10 | **0** | **1** | NC 2, NCB 1, AW = KMAX, NAW 1, SW 1, W 48 (W 56 where Stage 2 set it), S 24, PART 1; sizes of the recorded runs (read back at 8 x 8 KMAX 16 and at 64 x 64 KMAX 128) | **read back from the simulator's elaboration of the recorded bench** (docs/208 section 4) |
| **historical formal (F8)** | **8** | 1 | 2 | NC 2, NCB 1, AW = KMAX, NAW 1, SW 1, W 48 and 56, S 24, PART 1; sizes 4 x 4 (KMAX 4), 8 x 8, 16 x 16, 64 x 64 (KMAX 128) | by reading of the recorded tools (they typed these five values); the recipe replayed with read-back at 4 x 4 shows TW as the only difference from the candidate (docs/211 pass 7). The recorded checks themselves are PRE-CP: no read-back exists for them |
| **original Stage 1 formal (S1)** | 4 | 0 | 1 | 4 x 4, KMAX 4, NC 2, NCB 1, module defaults otherwise | by reading of the Stage 1 harness (its own parameter TW = 4) |

## 2. The matrix

| # | body of evidence | kind | configuration | provenance label | what it establishes, in its scope | category | what it does NOT establish |
|---|---|---|---|---|---|---|---|
| 1 | Stage 1 simulation baseline: 44 runs of the pinned unmodified engine (docs/137) | simulation | **H** | PRE-CP (read back afterwards: `DEFAULT(...)` at 64 x 64, `CUSTOM(...)` at 8 x 8; REFUSED as candidate) | the recorded behaviour of the pinned engine in bench configuration `full_streaming` | **historical simulation compatibility** | anything at CARB 1 or NBW 2; candidate behaviour |
| 2 | Stage 2 differential simulation: 52 of 52 identical, W 48 against W 56 (docs/146, docs/149) | simulation | **H**, W 48 and 56 | PRE-CP | equal results at the two accumulator widths on those workloads, at H | **historical simulation compatibility** (of the B56 direction) | the same at the candidate's CARB and NBW |
| 3 | Stage 1 formal obligation S1-F, closed by composition (docs/176, docs/182, docs/188 section 1) | formal | **S1** | PRE-CP | the sixteen interface assertions at the original Stage 1 configuration. **CLOSED within that scope; not reopened** | historical formal (own scope) | any other configuration |
| 4 | proof decomposition, final targeted activity and final residue (docs/163, docs/171, docs/176): control identity and refinement, interconnect and read-out identity, job-length invariant, Stage 1 assertions and correspondence "at candidate parameters" | formal and structural | **F8** (docs/163 parts at TW 4 and module defaults) | PRE-CP | **CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4, 16x16 AND 64x64 WITH TW=8, UNDER STATED ASSUMPTIONS AND VALIDATED DOMAINS** (owner, docs/187) | **historical formal equivalence** | the candidate tag width; simulation behaviour at any configuration |
| 5 | cell proofs (P3), converter differential proofs (P5), cell-control correspondence | formal, module level | `mx_cell` W 48 and 56, S 24; `win2f32` W 48 and 56. These modules have no TW, CARB or NBW | PRE-CP | as recorded, within the converter's validated domain (docs/151) | applies to H, F8 and C alike: module-level | full-range W 56 converter correctness (AE-1) |
| 6 | full-candidate formal campaign (docs/212; results docs/214) | structural and formal, with read-back in every check | **C** at 64 x 64; declared reduced sizes 4 x 4 and 16 x 16; W 56 and TW 8 only as declared comparison sides | computed by the infrastructure, per check | all 21 checks as required (docs/214): control identity and refinement, interconnect and read-out identity re-established at TW 10; the job-length results transferred by a structural tag-independence check; Stage 1 assertions and correspondence at 64 x 64 (supporting). **CONDITIONAL COMPOSITIONAL EQUIVALENCE at 4x4, 16x16 and 64x64 AT THE CANDIDATE'S ISOLATED-ENGINE PARAMETERS, under the same assumptions and domains** (recorded by the implementer within scope, for the owner's confirmation); 41.3 of 7,200 solver-seconds | **full-candidate verification (formal)** | candidate SIMULATION coverage; Architecture B persistent accumulation; IO-K; AE-1; whole-engine monolithic equivalence |
| 7 | PE-1.5 candidate runs through the subsystem top (docs/95 and its results) | simulation, integrated | the candidate, subsystem level | PRE-CP | PE-1.5's own conditional closure | a different body of evidence; not re-examined here | an isolated-engine baseline at C |
| 8 | T-1A structural timing proxy; AE-14 numerical model agreement; R1 real-tensor study | synthesis proxy; software | not engine-configuration evidence | - | as recorded (docs/166, docs/165, docs/173, docs/156) | - | - |

## 3. What follows

| statement | standing |
|---|---|
| "simulation evidence at the candidate configuration" for the isolated engine | **NONE EXISTS.** Rows 1 and 2 are at H. Baseline C of the Stage 3 matrix (docs/218) would be the first |
| "formal evidence at the candidate configuration" for the isolated engine | none before row 6; **row 6 is the first** (docs/214), formal and structural only |
| neither HISTORICAL flow establishes full-candidate isolated-engine coverage | recorded (owner, docs/210 item 1): H differs from C in CARB and NBW; F8 differs in TW |
| rows 1 to 5 | **valid in their scopes and unchanged.** Stage 1's simulation baseline remains accepted as the baseline of the pinned engine at H (docs/137); the TW 8 equivalence disposition stands as recorded; S1-F stays closed in its original scope |
| the earlier sentence "the distinction stands: simulation evidence at TW = 10, formal evidence at TW = 8" (docs/201 section 6) | incomplete: the two bodies differ in THREE engine parameters (TW, CARB, NBW), and neither is at the candidate's values of all three |
| use of the word "candidate" from here on | only for a configuration whose computed label is `CANDIDATE` or `CANDIDATE-REDUCED(...)` with every difference declared. For rows 1 to 5 the label is PRE-CP and the configuration name of section 1 is used |

## 4. Not changed by this correction

Architecture A normative; W = 48 production default; B56/S24 selected design direction (not normative); B64/S32 numerical reserve; Stage 2 research complete and conditionally accepted, not PASS; IO-K OPEN; AE-1 OPEN; whole-engine monolithic equivalence NOT ESTABLISHED (the three miters and the monolithic job-length induction remain TIMEOUT and are not rerun); reviews by agents of the author's model family only, no independent human review, no second toolchain.
