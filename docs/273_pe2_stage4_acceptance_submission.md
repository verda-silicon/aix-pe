# 273. PE-2 Stage 4: implementation, verification record and acceptance submission

> Status: **SUBMISSION FOR THE STAGE 4 ACCEPTANCE REVIEW** (owner, docs/267 section 13). Executed under the conditional release of docs/267 with the prerequisites recorded in docs/270. **Proposed disposition: NOT A FULL ACCEPTANCE. Several mandatory criteria are not established by their required evidence type (section 3). No unconditional verification closure is declared.** Ledgers: `results/pe2_s4/sim_ledger.jsonl`, `results/pe2_s4/formal_ledger.jsonl`, `results/pe2_s4/builds.jsonl`. Preregistrations: docs/271 (simulation), docs/272 with amendments 1 to 3 (formal). Contracts: S4C r3 (docs/268), architecture side `aix-arch` docs/139 at `4f6c7f9b` (read only).

## 1. What was built

| item | file | identity |
|---|---|---|
| ENG-P, the isolated product-capable engine | `pe2/stage4/rtl/mx_stream_p.v` | first version `b2047b0` (sha256 `661e1eea...`); **corrected `d3c2d56` (sha256 `339281682e9b94afa6abedeb60dfe64004628cbb431f0168802ab828e785ba57`)**, the version submitted |
| verification-only tuple checker | `tools/pe2_s4_ref.py` | validated by CK-1 to CK-10 (`tests/unit/test_pe2_s4_ref.py`); cross-check against pe2-n2.0: no disagreement |
| directed bench, scenario generators, runner, plan | `tb/pe2_s4/tb_s4.sv`, `tools/pe2_s4_directed.py`, `tools/pe2_s4.py`, `tools/pe2_s4_plan.py` | |
| formal harness and runner | `formal/pe2_s4/`, `tools/pe2_s4_formal.py` | |
| unchanged | ENG-R (`pe2/stage3/rtl/mx_stream_r.v`, sha256 `2cd7c9f3...`), `rtl/`, `model/`, `mx_cell`, `win2f32`, `aix-arch`, the PE-1.5 tag, production defaults | |

**The design defect found and corrected.** The non-author review of the formal harness (docs/272 section 7) found that an acknowledgment or abort presented in the cycle in which a faulted product's squashed slot retires set the cleanup flag again; afterwards acknowledgments were accepted but had no effect. A second path: an abort of a LIVE or FINAL product left the product-slot flag set. Corrected in `d3c2d56`. No simulation case had exercised the race.

## 2. Execution

| class | ceiling | used | result |
|---|---|---|---|
| simulation attempts | 236 | **236** | 231 PASS; 2 INFRA_FAILURE (simulator output directory not created; I first guessed a sandbox cause, which was wrong); **3 FAILED**: `ps_backpressure_8_c` and `px_abort_staged_8_c__r2` (scenario defects; corrected variants passed), `px_abort_then_start_8_c` (monitor criterion, section 4 item 1). Of the 236, **216 ran on the FIRST engine (`661e1eea`, the diagnostic run included) and 20 on the corrected engine** (19 repetitions, of which 18 passed and 1 failed on a scenario defect, plus its corrected variant, which passed: all abort, fault and acknowledgment cases touched by the correction, both 64 x 64 dual-product runs, 3 compatibility samples) |
| solver-seconds | 11,290 (8,890 / 1,800 / 600) | **897.3** | 56 attempts: 41 PASS, 7 negative controls found, **4 TIMEOUT**, **3 FAILED**, 1 VACUOUS (a runner miscount, section 4 item 4); all on the corrected engine. By allocation: MA-1 560.0; MA-2 77.4; MA-3 30.5; MA-4 81.7; MA-6 120.0; MA-7 27.7; MA-9 0 (structural); SA-1, DG unused |
| synthesis attempts | 4 | 0 | supporting only; not run |

Element conversions compared in simulation: **62,529 VALIDATED** (converter-input tuple and binary32 result equal to the checker) and **57 OBSERVED-ONLY** (outside the 48-bit domain: tuple equal, result recorded, not judged); **0 tuple mismatches** in any run. Longest products: declared total 32,768 on reduced engines with rows of extreme positive and negative terms: accumulators exactly +/-(2^55 - 511 x 2^39).

## 3. The twelve mandatory criteria

| criterion | required evidence (docs/259, docs/269) | obtained | status |
|---|---|---|---|
| **M-1** legacy tied-off compatibility | DIF; IND product machine | DIF: 52 of 52 equal to the recorded results (first engine; 2 repeated on the corrected one). **IND: product machine of ENG-P tied off and the existing engine, ESTABLISHED at 4 x 4, 16 x 16 and 64 x 64 (direct, step 487.5 s), cover reached, control found** (corrected engine) | **MET.** The correction is unreachable with every start SINGLE, and the proof is on the corrected engine |
| **M-2** single-job compatibility with ENG-R | DIF; IND product machine | DIF: 30 of 30 (22 Stage 3 scripts with logs byte-identical to ENG-R's Stage 3 logs; 8 auto-reference runs) on the first engine, 1 repeated. **IND: `pm2_ind_4x4k4` FAILED at depth 1 (no hypothesis: my repeated Stage 3 mistake) and `__r2` FAILED at depth 2 on the data-equality assertion; cause NOT analysed** | **NOT MET by its required type** |
| **M-3** product lifecycle | IND; DIF | IND: the lifecycle group (56 list properties + 16) ESTABLISHED at 4 x 4, 16 x 16, 64 x 64 (64 x 64 on the cut model, route T-b; witnesses: the 4 x 4 cover and the 64 x 64 simulation runs); cover reached; control found. DIF: P-L 28 of 28, P-X mode cases | **MET for the properties listed** (legal transitions; product state against staging and slots; no row and no completion before FINAL). Not proved as a property: initialization only by FIRST (shown by DIF and by M-10's exact tuples) |
| **M-4** K accounting and local legality | IND; REL; CMB; DIF | CMB acceptance conditions and the chain 1 <= KA <= KT <= 32,768, KA = KT in FINAL, accounts moving only at acceptance: ESTABLISHED at 4 x 4, 16 x 16, 64 x 64. DIF: P-K 18 of 18 (every refusal reason; 32,768). **Not planned: REL two-run; KC ghost and KI-1 to KI-6** | **PARTLY MET** |
| **M-5** product-level overflow | ARI + nine premises | ARI (docs/257); **B-1 cell bound to 32,768 terms ESTABLISHED** (`cb_*__r2`); B-5, B-6, B-9 through M-4's established properties; DIF exact at both signed extremes. **Not planned: the term-count invariant (B-4) and the composition** | **NOT MET** (premises B-2 to B-4, B-7, B-8 not established by proof) |
| **M-6** reference lifetime and scale association (carried S4-SA) | IND; CMB; STR; DIF | **all three 4 x 4 checks TIMED OUT** (`sc_base` 30 s, `sc_cover` 60 s, `sc_canary` 30 s); nothing larger ran. DIF: the scale exponent of every compared element equals the checker's (62,586 elements) | **NOT MET by proof. The Stage 3 limitation VL-1 is NOT discharged** |
| **M-7** refusal has no effect | REL; DIF | DIF: every refusal reason followed by a correct product. REL not planned | **NOT MET by its required type** |
| **M-8** failed launch, invalidation, abort (carried S4-FL) | REL; IND; DIF | The failed-launch and held-error group ESTABLISHED at 4 x 4, 16 x 16, 64 x 64 (post-failure state; ERROR for product blocks and no state for a standalone job; nothing accepted in ERROR; the mode locked; ERROR left only to IDLE and only by a completed cleanup; a cleanup request squashes the product's slot); cover reached; control found. DIF: P-X 36 of 36 on the first engine, the abort and fault cases repeated on the corrected engine. Not planned: the release-once ghost | **MET except the release-once ghost (not planned).** The Stage 3 limitation VL-2 is discharged for the properties listed, single job included |
| **M-9** no successful result of an invalid or incomplete product | IND ghost history; DIF | rows and completions of a product only in FINAL, FINAL only from a launched LAST at KA = KT (in the lifecycle and K groups, established at three sizes); DIF in every fault, abort and refusal case | **PARTLY MET** |
| **M-10** bounded multi-K differential | DIF | P-N 30 of 30 and every directed product: 0 tuple mismatches; validated and observed-only tallied separately | **MET** (first engine; P-N 64 x 64 sample repeated) |
| **M-11** two-product SPLIT and partition independence | REL; DIF; STR | DIF: P-S 12 of 12 after one corrected scenario (interleavings, simultaneous starts, finalize-while-live, fault, abort, backpressure, mode lock), 64 x 64 dual-product cases repeated on the corrected engine. STR: the structural closure. REL not planned | **NOT MET by its required type** (DIF only) |
| **M-12** concrete-engine applicability | STR | **9 of 9**: negative control found; real cells and converters against the abstraction and W 56 against W 48; converter inputs from their column only and the cell chain; the instrumented copy against the plain engine; at 4 x 4, 16 x 16, 64 x 64 | **MET** |

**Met: M-1, M-3 (listed properties), M-10, M-12. Partly met: M-4, M-8, M-9. Not met by required type: M-2, M-5, M-6, M-7, M-11.**

## 4. Open findings and errors, stated plainly

| # | item |
|---|---|
| 1 | `px_abort_then_start_8_c` (first engine) FAILED its preregistered monitor criterion: 2 cycles in which a term of reference-using work was aligned below its operand; every tuple correct. Hypothesis: run-out terms of the ABORTED product aligned against the next product's new references. A diagnostic variant that configures the next product only after the aborted work has gone shows 0 such cycles: **supports, does not prove.** Whether the engine should hold new reference writes until aborted work has gone is a semantic question for the owner (E4-35, E4-37 speak of earlier work still to be output; this work is never output) |
| 2 | `pm2_ind_4x4k4__r2`: the data-equality assertion of the ENG-R / ENG-P product machine failed in the step. Not analysed; it may be a missing strengthening or a real difference (ENG-P does not write the scale snapshot for reference-using work, but that register is not in the compared data group) |
| 3 | the scale-association checks timed out at 4 x 4 at 30 to 60 s; the other groups of the same size completed in 0.3 to 17 s. Not analysed. The diagnostic reserve was not used |
| 4 | my verification-infrastructure errors in this round: a simulator directory not created (2 attempts; one rerun justified by a wrong guess); induction depth 1 preregistered again (Stage 3 S3-A1); covers counted by source line (one VACUOUS verdict, the solver log shows all six reached; recorded class kept); two edits that commented out code (refused or crashed invocations, nothing started); one smoke test that executed four structural comparisons outside the ledger (disclosed in docs/272 section 1, not counted) |
| 5 | the non-author reviews (docs/270 section 3; docs/272 section 7) were by the same model family, briefed by me; the harness changes after review were not reviewed again; no human sign-off |
| 6 | most simulation evidence is on the first engine; the argument that the correction cannot change those results rests on the correction touching only product cleanup and abort state, plus 19 repetitions; it is not a proof |

## 5. Preserved

Unit-test baseline 335 with four exclusions preserved; on the committed tree `22ef617` the suite gives **354 passed, 0 failed** (335 + 19 new tests of this stage), the same four files excluded; the excluded tests are not re-established. IO-K, IO-F1 to IO-F5, OB-2, OB-3, OB-8, AC-70, AC-73, AC-76, G-2, AE-1, distributed Reference–Operand Binding, the issuer guarantees N-10: all OPEN. No second solver, no toy run, no Stage 5, no change to `aix-arch`, `aix-isa`, `aix-compiler`, production defaults or the PE-1.5 tag. CI: NO RESULT — ACCOUNT BILLING REFUSAL; not triggered.

## 6. Decisions requested

1. Disposition of Stage 4 with the criteria of section 3 as they stand.
2. Whether a follow-up is authorized for M-2 (analysis of the product-machine step), M-6 (analysis of the scale-association timeouts), and the REL, ghost and term-count evidence that was not planned (M-4, M-5, M-7, M-8, M-11), and with what budget (unused: 10,392.7 solver-seconds of the released 11,290, in their allocations; no simulation attempts remain).
3. The semantic question of section 4 item 1.
