# 214. PE-2 full-candidate formal campaign: results

> Status: **RESULTS OF AN AUTHORIZED, PREREGISTERED CAMPAIGN** (owner: docs/203 item 8, docs/210 item 3; preregistration docs/212, commit `b5e2b4f`, before the first check). **All 21 checks were executed, each once, and every one ended with the outcome its acceptance criterion requires: 13 of 13 structural checks (12 ESTABLISHED, the negative control FOUND) and 8 of 8 solver checks (7 ESTABLISHED, the canary FOUND). Solver time used: 41.3 of 7,200 seconds; no check came near its limit; no timeout, no error, no refusal, no retry.** No RTL simulation, no synthesis, no functional RTL change. Every model's engine parameters were read back from its own elaboration and compared with the candidate before use. The limitations of section 4 belong to the result. Ledger: `results/pe2_cc/ledger.jsonl`; manifests: `results/pe2_cc/manifests/`; names started: `results/pe2_cc/attempts.jsonl` (21 lines).

## 1. Results (label and configuration hash as computed by the infrastructure; cited rows are checked against the ledger by `doc_check()`)

| check | configuration label | hash | kind | outcome | solver-seconds | elaboration seconds | detail |
|---|---|---|---|---|---|---|---|
| `idnc10neg_4x4k4` | CANDIDATE + CANDIDATE-REDUCED(AW, C, CW, KMAX, KW, R, RW) + CANDIDATE-REDUCED(AW, C, CW, KMAX, KW, R, RW, TW, W) + CANDIDATE-REDUCED(W) | `85734860b1719fec` | structural | **CANARY FOUND (non-vacuous)** | 0 | 2.2 | undeclared TW 8 side REFUSED by provenance (one reason: TW); declared, the comparison reports differences at `out_tag`, `out1_tag` and the tag registers |
| `idnc10_4x4k4` | CANDIDATE + CANDIDATE-REDUCED(AW, C, CW, KMAX, KW, R, RW) + CANDIDATE-REDUCED(AW, C, CW, KMAX, KW, R, RW, W) + CANDIDATE-REDUCED(W) | `6df388d05dd19b9f` | structural | **ESTABLISHED** | 0 | 2.2 | control closures identical; 74 state elements, 13 outputs |
| `ref10_4x4k4` | CANDIDATE + CANDIDATE-REDUCED(AW, C, CW, KMAX, KW, R, RW) + CANDIDATE-REDUCED(AW, C, CW, KMAX, KW, R, RW, W) + CANDIDATE-REDUCED(W) | `6df388d05dd19b9f` | structural | **ESTABLISHED** | 0 | 3.3 | concrete = abstraction at W 48; concrete W 48 = concrete W 56 |
| `xc210_4x4k4` | CANDIDATE + CANDIDATE-REDUCED(AW, C, CW, KMAX, KW, R, RW) + CANDIDATE-REDUCED(AW, C, CW, KMAX, KW, R, RW, W) + CANDIDATE-REDUCED(W) | `6df388d05dd19b9f` | structural | **ESTABLISHED** | 0 | 1.7 | interconnect identical; read-out bit-uniform from the right cells; 16 cells, 4 converters |
| `twi_4x4k4` | CANDIDATE + CANDIDATE-REDUCED(AW, C, CW, KMAX, KW, R, RW) + CANDIDATE-REDUCED(AW, C, CW, KMAX, KW, R, RW, TW) | `070818653e201303` | structural | **ESTABLISHED** | 0 | 4.6 | property cones identical; 65 properties (expected 65); 85 state elements; no tag-path element in either cone; positive control: the detector finds the tag path in the S1 model |
| `idnc10_16x16k128` | CANDIDATE + CANDIDATE-REDUCED(C, CW, R, RW) + CANDIDATE-REDUCED(C, CW, R, RW, W) + CANDIDATE-REDUCED(W) | `cea3b9535c656888` | structural | **ESTABLISHED** | 0 | 37.6 | control closures identical; 182 state elements, 13 outputs |
| `ref10_16x16k128` | CANDIDATE + CANDIDATE-REDUCED(C, CW, R, RW) + CANDIDATE-REDUCED(C, CW, R, RW, W) + CANDIDATE-REDUCED(W) | `cea3b9535c656888` | structural | **ESTABLISHED** | 0 | 65.7 | concrete = abstraction at W 48; concrete W 48 = concrete W 56 |
| `xc210_16x16k128` | CANDIDATE + CANDIDATE-REDUCED(C, CW, R, RW) + CANDIDATE-REDUCED(C, CW, R, RW, W) + CANDIDATE-REDUCED(W) | `cea3b9535c656888` | structural | **ESTABLISHED** | 0 | 43.2 | interconnect identical; read-out bit-uniform from the right cells; 256 cells, 16 converters |
| `twi_16x16k128` | CANDIDATE + CANDIDATE-REDUCED(C, CW, R, RW) + CANDIDATE-REDUCED(C, CW, R, RW, TW) | `9e349bae79cc626e` | structural | **ESTABLISHED** | 0 | 62.8 | property cones identical; 809 properties (expected 809); 817 state elements; no tag-path element in either cone |
| `s1c10_base` | CANDIDATE | `179c7c29eb2d864f` | solver | **ESTABLISHED** | 1.8 | 389.9 | 36 assertions, 3 assumptions, 3 covers elaborated, as expected |
| `s1c10_ind` | CANDIDATE | `179c7c29eb2d864f` | solver | **ESTABLISHED** | 18.3 | 0.1 | 36 assertions, 3 assumptions, 3 covers elaborated, as expected |
| `s1c10_ind_rst` | CANDIDATE | `179c7c29eb2d864f` | solver | **ESTABLISHED** | 11.1 | 310.8 | 36 assertions, 3 assumptions, 3 covers elaborated, as expected |
| `s1c10_cover` | CANDIDATE | `179c7c29eb2d864f` | solver | **ESTABLISHED** | 5.2 | 0.1 | covers reached at steps c_full_done 6, c_p1_done 6, c_two_out 5 |
| `fwd10_base` | CANDIDATE | `3d15cf940ec8e9f9` | solver | **ESTABLISHED** | 0.6 | 3254.0 | 24 assertions, 39 assumptions, 5 covers elaborated, as expected |
| `fwd10_ind` | CANDIDATE | `3d15cf940ec8e9f9` | solver | **ESTABLISHED** | 1.2 | 0.0 | 24 assertions, 39 assumptions, 5 covers elaborated, as expected |
| `fwd10_ind_rst` | CANDIDATE | `3d15cf940ec8e9f9` | solver | **ESTABLISHED** | 1.6 | 121.3 | 24 assertions, 39 assumptions, 6 covers elaborated, as expected |
| `fwd10_canary` | CANDIDATE | `3d15cf940ec8e9f9` | solver | **CANARY FOUND (non-vacuous)** | 1.5 | 121.0 | the deliberately false assertion is found |
| `idnc10_64x64k128` | CANDIDATE + CANDIDATE-REDUCED(W) | `17a8df6f9097eb78` | structural | **ESTABLISHED** | 0 | 214.7 | control closures identical; 614 state elements, 13 outputs |
| `ref10_64x64k128` | CANDIDATE + CANDIDATE-REDUCED(W) | `17a8df6f9097eb78` | structural | **ESTABLISHED** | 0 | 328.8 | concrete = abstraction at W 48; concrete W 48 = concrete W 56 |
| `twi_64x64k128` | CANDIDATE + CANDIDATE-REDUCED(TW) | `b2684dc75c6a7e71` | structural | **ESTABLISHED** | 0 | 491.4 | property cones identical; 12425 properties (expected 12425); 12385 state elements; no tag-path element in either cone |
| `xc210_64x64k128` | CANDIDATE + CANDIDATE-REDUCED(W) | `17a8df6f9097eb78` | structural | **ESTABLISHED** | 0 | 225.3 | interconnect identical; read-out bit-uniform from the right cells; 4096 cells, 64 converters |

| totals | |
|---|---|
| structural checks | 13 of 13 executed; 12 ESTABLISHED, 1 negative control FOUND |
| solver checks | 8 of 8 executed; 7 ESTABLISHED, 1 canary FOUND |
| solver time | **41.3 s of 7,200 s**; largest single check 18.3 s of its 900 s limit. **The unused 7158.7 s expire with this campaign; nothing is carried to any other activity** |
| stop rule | never triggered |

Reading of the labels: a check elaborates several models; the label joins the labels of all of them. `CANDIDATE` is a model whose every read-back parameter equals the candidate's (at 64 x 64: the engine's seventeen, the cell's two, the converter's one). `CANDIDATE-REDUCED(...)` lists the DECLARED differences of a model: the reduced size; `W` on the B56 side; `TW` on the TW 8 comparison side of `twi_*` and of the negative control. No model had an undeclared difference except the one the negative control presents on purpose.

## 2. What is established, by premise of the compositional equivalence (docs/188 sections 2 and 3)

| premise | at TW 8 (PRE-CP records) | at the candidate's engine parameters (this campaign) | sizes |
|---|---|---|---|
| P1 control network identical at W 48 and W 56; concrete control = the abstraction's | `idnc_*`, `ref_*` | **`idnc10_*`, `ref10_*`: ESTABLISHED** | 4 x 4, 16 x 16, 64 x 64 |
| P4 interconnect identical, read-out bit-uniform, equal converter side inputs | `xc2_*` | **`xc210_*`: ESTABLISHED** | the same |
| P2 job-length invariant | `jlc_*` (4 x 4, 16 x 16), `jd_*` (64 x 64, 4 x 4) | **TRANSFERRED by `twi_*`: ESTABLISHED.** The property cone of the job-length model is the same object at the two tag widths and contains no element of the tag path, so the recorded solver results are results about the candidate-tag-width model. No solver check was rerun | the same |
| P3 cell, P5 converter (differential, sign-extended inputs), cell-control correspondence | module-level records | unchanged; the read-back shows the cell and converter of every model at W 48 or W 56, S 24 | - |
| negative control | `envneg_4x4k4` | **`idnc10neg_4x4k4`: FOUND**, by the provenance check and by the structural comparison | 4 x 4 |
| supporting, not a premise: Stage 1 interface assertions and their correspondence | `s1c_*`, `fwd_*` | **`s1c10_*`, `fwd10_*`: ESTABLISHED; canary FOUND** | 64 x 64 |

## 3. Disposition, updated within the established scope only (owner, docs/210 item 3: "Update equivalence dispositions only within the established scope")

> **CONDITIONAL COMPOSITIONAL EQUIVALENCE (W = 48 AGAINST W = 56) ESTABLISHED AT 4x4, 16x16 AND 64x64 AT THE CANDIDATE'S ISOLATED-ENGINE PARAMETERS (TW=10, CARB=1, NBW=2, NC=2, NCB=1, AND EVERY OTHER ENGINE PARAMETER AS READ BACK), UNDER THE STATED ASSUMPTIONS AND VALIDATED DOMAINS OF docs/188 SECTION 2.**

| | |
|---|---|
| who records it | the implementer, under the owner's instruction to update within scope; **for the owner's confirmation at the joint review** |
| what it replaces | "TW = 10 candidate equivalence: NOT ESTABLISHED" (docs/188 section 2). The TW 8 statement stays as the historical record |
| reduced sizes | 4 x 4 (KMAX 4) and 16 x 16 are DECLARED reductions of the candidate (R, C and the widths; at 4 x 4 also KMAX and AW). Only the 64 x 64 models are the candidate configuration itself |
| unchanged assumptions and domains | the full shape contract at `start`, **IO-K: OPEN, assumed, not discharged**; registered `out_ready`; the engine in isolation; clock-aligned reset; at most 128 terms per job per cell; **the converter DIFFERENTIALLY only and on sign-extended 48-bit inputs only (AE-1 not part of it)** |
| kind of evidence, unchanged | P1 and P4 structural; P2, P3, P5 solver results; the step from the premises to equal result words is a WRITTEN argument, machine-checked at no size |
| NOT established, and not inferred | whole-engine monolithic equivalence (the miters and the monolithic induction remain TIMEOUT, not rerun); **candidate SIMULATION coverage: none exists** (docs/213); **Architecture B persistent-accumulation correctness**; any other size, KMAX or parameter set; W 64 / S 32 |

## 4. Limitations and observations that belong to the result

| | |
|---|---|
| **an unexplained slow elaboration** | the model of `fwd10_base` took 3,254 s to elaborate; the same recipe with one more define (`fwd10_ind_rst`, `fwd10_canary`) took 121 s each, and its TW 8 counterpart 128 s. The process was at full CPU inside Yosys's front end the whole time. The model it produced has the expected property counts (24, 39, 5), passed the audit and the read-back. **The cause was not determined.** Elaboration time is not solver time and no limit applies to it, but the anomaly is unexplained and is reported as such |
| **the cover run shows less than its name suggests** | all three covers were reached by step 6 at 64 x 64, as at 4 x 4. `c_full_done` is "a job completes and SOME job with more than R / 2 rows has been accepted"; it does not require the completed job to be the large one. It therefore shows the assertions are not vacuous on an engine that accepts and completes jobs; **it does not witness a FULL-mode job of more than 32 rows running to completion.** My estimate in docs/212 that this cover needs about 36 steps was wrong, in the harmless direction |
| a concurrent load during one solver check | the unit-test suite was run by me while `s1c10_ind` was solving. Its recorded 18.3 s (8.1 s at TW 8) is probably inflated by that. It is far inside the 900 s limit; solver time is measured as wall time |
| free-reset base cases | `s1c10_ind_rst` and `fwd10_ind_rst` are induction steps; their base case under a free reset is an argument from the first-cycle-reset base, as preregistered (docs/212 section 6) |
| the tag-width transfer | `twi_*` compares structural signatures of the property cone as computed by the repository's own tool (`tools/pe2_fc_struct.py`), which ignores register initial values (review A, docs/181). It is evidence of identity of the cone's logic, by one tool |
| the runner | new code for the read-back, the tag-width check and the ledger flow, rehearsed on a toy only before the campaign; it ran without an error |
| review | none independent: no human review, no second toolchain, no reviewer agent for this campaign |
| what the read-back covers | the parameters of the engine, cell and converter modules of each model. It does not attest the harness's tie-offs or assumptions, which are as in the recorded checks |

## 5. Execution accounting of the campaign

| class | authorized | executed |
|---|---|---|
| structural checks | 13 | 13 |
| solver checks | 8 | 8 |
| solver time | 7,200 s; 900 s per check | **41.3 s; maximum 18.3 s** |
| RTL simulation | 0 | 0 |
| synthesis | 0 | 0 |
| functional RTL change | 0 | 0 |
| retries, contingency | none authorized | none |
| wall time | - | about 1 h 40 min, of which 54 min the one slow elaboration |
