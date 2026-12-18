# 221. PE-2 configuration clarification CC-1 (RW, CW, KW), and three records about the full-candidate campaign

> Status: **VERSIONED CLARIFICATION (version CC-1, 2026-12-18) and RECORDS** (owner, docs/220 items 1, 2, 3). Nothing was run for this document: no elaboration, no solver, no simulation. **The pinned candidate file `spec/pe1_5/candidate_configuration.yaml` (sha256 `305a6376...2c28`) and every historical specification file are byte-identical to before; no tool and no map entry is changed by this document.** CC-1 applies to the PE-1.5 candidate configuration at the pinned revision (tag `pe1_5-conditional-closure`) and to verification executed after commit `eec92aa`; it does not relabel earlier records.

## 1. Recorded at the owner's instruction

| | |
|---|---|
| provenance work package | **COMPLETE (owner).** All ten elaboration passes are preserved, the four historical failures among them (`results/pe2_cprov/attempts.jsonl`, `attempts_r2.jsonl`). The actual-engine negative control and the three candidate dry runs are accepted. **The accepted infrastructure (`tools/cprov.py`, the parameter map, read-back inside each check) is REQUIRED for every future candidate-labelled verification.** No further provenance elaboration and no toy solver execution is made |
| equivalence disposition, **confirmed by the owner** | **CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4, 16x16 AND 64x64 UNDER THE RESOLVED CANDIDATE ISOLATED-ENGINE PARAMETERS, STATED ASSUMPTIONS AND VALIDATED DOMAINS.** This wording replaces the implementer's wording of docs/214 section 3, which was recorded "for the owner's confirmation" |
| preserved with it | TW = 10, CARB = 1, NBW = 2; the complete applicable resolved parameter scope (docs/214 section 1; docs/211 pass 10); the IO-K assumptions (OPEN, assumed, not discharged); the sign-extended W 48 converter-domain restriction; one toolchain; no independent review of this campaign; **no candidate isolated-engine simulation evidence** |
| not generalized | full-range W 56 converter correctness (AE-1); persistent multi-K accumulation (Architecture B) |
| stages | Stage 1 CLOSED within its original scope. Stage 2 feasibility research COMPLETE and conditionally accepted, not an unconditional PASS |
| budgets | every unused campaign budget has EXPIRED (7,158.7 of the 7,200 solver-seconds among them). No additional formal campaign is authorized |

## 2. CC-1: RW, CW, KW

Three different things carry these names. They were not kept apart in the candidate file's description.

| | RW | CW | KW | what it is | where |
|---|---|---|---|---|---|
| **literal default** | 4 | 4 | 5 | the default TEXT of the parameter in the source: of `matrix_subsystem_top` and of `mx_stream` alike. It is the right width for the default sizes R = 8, C = 8, KMAX = 16 and for nothing else | `rtl/matrix_subsystem_top.sv` line 28; `rtl/matrix/mx_stream.v` lines 29 to 30 |
| **derived parameter** | f(R) | f(C) | f(KMAX) | the value every recorded build passes: **f(x) = max(1, ceil(log2 x)) + 1** | `tools/gen_params.py` line 104 (`generics()`, with `_log2` of line 20); the same convention in `legacy/tb/p51.py` and in the formal runners (`(x - 1).bit_length() + 1`, equal to f for x >= 2) |
| **actual resolved build value, candidate size** (R = 64, C = 64, KMAX = 128) | **7** | **7** | **8** | what the tools ELABORATED | read back in the simulator flow (docs/208 section 4, 64 x 64) and in the formal flow (docs/211 pass 10; every 64 x 64 model of docs/214) |

| point | clarification |
|---|---|
| what the candidate file says | under `not_named_by_the_run_so_at_the_rtl_default` it lists `RW: '4'`, `CW: '4'`, `KW: '5'`. **Those entries are the literal defaults.** The description of that section ("parameters the run does not name take the default") is NOT true for these three: the generator overwrites them from R, C, KMAX on every build, whatever the workload names. The same section's `TW: '10'` IS a resolved value (the generator sets 10 explicitly and the subsystem top's default is also 10) |
| the candidate's RW, CW, KW | **7, 7, 8: the derived values at the candidate's R, C, KMAX.** A build with 4, 4, 5 at 64 x 64 could not index the array and was never made |
| the file is not edited | it is pinned evidence of PE-1.5 (docs/95) and a historical test requires `spec/` byte-identical. CC-1 is the correction of its READING |
| **the parameter map and this override, made explicit** | the map (`tools/cprov_parameter_map.yaml`, pmap-1.1) gives RW, CW, KW as `derive: clog2(...) + 1` and does not read the three keys of the candidate file. Until this document that was a difference between the map and the candidate file stated only in a table of docs/211. **It is hereby declared: for exactly these three parameters the provenance infrastructure uses the derivation rule and NOT the literal entry of the candidate file; the authority for doing so is this clarification and the two read-backs, not the map by itself.** No other candidate-file value is overridden by the map: every other engine parameter is taken from a key of the file, derived from keys by the subsystem top's own expressions (AW, SW, NAW), or fixed because the candidate build does not pass it (W, S, PART), each with its citation in the map |
| what is NOT done now | the map and the tool are not changed: a change would have to be exercised by the self-tests, which elaborate toy modules, and no elaboration is authorized. **Carried to the first infrastructure task of a future Stage 3 release** (docs/223): map version pmap-1.2 with an explicit field on RW, CW, KW naming the overridden candidate key and citing CC-1, and a consistency-record line that shows the override whenever it applies, so that it can never again be silent |
| scope | the PE-1.5 candidate at the pinned revision; the isolated engine and `mx_feed` (which take the same three widths). A later design revision whose generator derives widths differently is not covered |
| FW | the candidate file lists `FW: '3'` in the same section; the generator derives FW = max(1, ceil(log2 (F + 1))) = 3 at F = 4, which happens to equal the listed text. FW is not an engine parameter; noted so that the coincidence is not read as confirmation of the section's description |

## 3. Three records about the campaign (docs/214), at the owner's instruction

| record | text |
|---|---|
| **unexplained performance anomaly** | the elaboration of the model of `fwd10_base` took 3,254 s; the same recipe with one more define took 121 s twice, and its TW 8 counterpart 128 s. The cause is NOT determined. **It is not rerun and no root-cause investigation is made (owner).** The model passed its property-count audit and its parameter read-back; elaboration time is outside every limit of the campaign |
| **cover interpretation, corrected and preserved** | `s1c10_cover` reached its three covers by step 6. `c_full_done` requires a completed job AND that some job with more than R / 2 rows has been accepted; it does not require them to be the same job. The run shows the assertions are not vacuous on an engine that accepts and completes jobs. **It does not witness a FULL-mode job of more than 32 rows running to completion**, and no document may cite it for that |
| **ordering rule for future campaign plans** | **essential acceptance checks are ordered before supporting checks.** A check whose outcome a disposition depends on is started before any check that only supports it, so that a stop caused by a supporting check cannot leave an essential one unstarted. (In docs/212 the four 64 x 64 structural premises were ordered after the eight supporting solver checks; it did no harm only because nothing failed.) |
