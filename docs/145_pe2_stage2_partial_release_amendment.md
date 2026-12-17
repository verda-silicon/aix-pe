# 145. PE-2 Stage 2: partial release, independence from the Docker failures, execution-order amendment (recorded BEFORE the first Stage 2 run)

> Status: AMENDMENT A-1 to the preregistration docs/139, committed before any Stage 2 run. Authorization: docs/143 items 4 to 6. docs/139 itself is not edited; where this document and docs/139 differ, this document governs, and it changes ONLY the prerequisite and the order of execution. Matrices, harnesses, limits, hypotheses, triggers and budgets are those of docs/139 and `results/pe2_s2/plan.json`, unchanged.

## 1. What is released, what stays conditional

| part of Stage 2 | status under docs/143 | budget (unchanged; nothing borrowed from Stage 1) |
|---|---|---|
| formal verification (docs/139 section 3, including the structural `control_cone`) | RELEASED independently of the Docker regression | 4 solver-hours = 14,400 s; at most 3,600 s per check |
| synthesis (docs/139 section 4) | RELEASED independently of the Docker regression | 12 runs |
| accumulator-widening "implementation" | RELEASED. By docs/139 section 1 it consists of instantiating the unmodified pinned modules with `W = 56`; no source is edited. Should an RTL refinement turn out to be required for W = 56, it is made only as an isolated generated copy outside `rtl/`, recorded with its difference, and reported; nothing beyond widening | - |
| differential simulation (docs/139 section 2) | CONDITIONAL: starts only if the third Docker invocation (docs/144) passes. Otherwise it stays blocked and is reported as blocked | 64 runs |

## 2. Why the reported Docker failures do not affect the formal and synthesis parts

The Docker regression is `make lint unit` and `make pe1_5d-reports` of the PE-1.5 tag inside a container whose purpose is the CI's SIMULATOR version (Verilator 5.020 against the local 5.054). Its failures (docs/138 section 5) and their relation to the released parts:

| Docker failure | what it concerns | used by Stage 2 formal or synthesis? |
|---|---|---|
| invocation 1: `git` missing in the established image | the container image | no. Formal and synthesis run on the host; the snapshot check of `tools/vinfra.py` uses the host's git, as in Stage 1 |
| invocation 2: `yosys` missing in the established image (`tools/pe1_5a_report.py` prints a tool line) | the container image; a PE-1.5 document generator | no. Formal and synthesis use the host's Yosys 0.71 (+ yosys-smtbmc, Z3 5.5.0), the tool chain of every formal and synthesis record of this repository including Stage 1; its version is recorded in every manifest. The PE-1.5 document generators are not called |
| invocation 2: one total of docs/87 differs under Python 3.12 (float summation; docs/144 section 2) | the interpreter of the container; a PE-1.5 document generator | no. Stage 2 runs under the host's Python 3.11.4, and no Stage 2 result is a rounded float total computed with `sum`: solver seconds are recorded per check and budget totals are formed from them with the policy of docs/144 section 2 (exact decimal sum of the recorded values) |
| (what did NOT fail) lint of all 59 configurations under Verilator 5.020, twice | the simulator front end | - |

What the Docker gate does bear on is SIMULATION under the CI's simulator version: the Stage 2 differential simulation compares Verilator runs with the Stage 1 records, and it is the part kept conditional. Formal verification and synthesis use neither Verilator, nor the container, nor any tool that failed there. Their reproducibility rests on their own prerequisites, checked by the runner before every run: (a) the pinned snapshot `build/pin_pe1_5` at `be36f63`, clean; (b) source manifests with sha256 in every record; (c) the automatic ledger with budget enforcement and the rule that a check is never run twice; (d) tool versions in every manifest; (e) property-count audit, covers and canaries (non-vacuity). These are the Stage 1 infrastructure, whose LOCAL readiness was reviewed (docs/137 item 2); its CI validation remains unexecuted (CI: NO RESULT), which is stated with every result.

## 3. Execution order (the only change to docs/139)

docs/139 says "no Stage 2 run starts before the PE-1.5 Docker regression has passed". Replaced, by docs/143 item 4, with:

1. Development elaboration of the three harnesses (they have never been elaborated): `dev-formal` runs with short limits, LEDGERED and charged to the 1,200 s development part of the solver budget. A harness defect found here is corrected and recorded before the preregistered check of that harness is run; a preregistered check is never rerun.
2. Formal checks in the order of `plan.json`: `conv_*`, `cell_*`, `bound56_*`, the miters, then `control_cone`.
3. Synthesis: the pairs cell, converter (diagnostic), 8 x 8, 16 x 16, then 64 x 64 at W = 48 and W = 56 one after the other; the contingency pair only under the conditions of docs/139 section 4.
4. Differential simulation: only after a PASS of the third Docker invocation. "The first finding expected" of docs/139 section 1 (whether the unmodified sources elaborate at W = 56) is therefore obtained from the formal and synthesis elaborations instead of the first simulation build.

Solver checks are not run while the Docker regression is running on the same machine (wall-clock limits would be distorted). Stops are those of docs/139 section 5, without "Docker regression blocked" for the formal and synthesis parts.

## 4. Unchanged limits of every statement

W = 48 against W = 56 at S = 24 only; no W = 64. No Architecture B semantics, continuation, product-wide metadata, partition-local flush, sequencer behaviour, L1 or system-side change, or default change. The Stage 1 formal obligation stays NOT ESTABLISHED; equivalence to the existing engine does not establish its correctness. Generic synthesis is structural evidence; physical timing and area stay NOT EVALUATED; AC-76 is not closed.

## 5. Amendment A-2 (recorded BEFORE execution, after the first nine formal checks): the induction checks at k = 2

**What happened.** Of the first nine preregistered checks, seven ended as planned (`conv_equiv`, `conv_cover`, `conv_canary`, `cell_base`, `cell_cover`, `cell_canary`, `bound56_base`). **`cell_induction` and `bound56_induction` (k = 1) ended NOT ESTABLISHED after 0.1 s each**: the induction step failed (`e_acc`, `e_flags`, `e_pipe`, `g_n`; `g_n`). Both records stay; neither check is run again; H2-3 is NOT met as preregistered for these two checks.

**Diagnosis (from the elaborated model, no further run).** The failure is of the induction STEP, whose trace starts in an arbitrary, not necessarily reachable state; it is not a counterexample to the equivalence (the bounded checks from reset hold). Cause, a defect of the preregistered depth and not of the engine: the properties are written in a clocked block, and Yosys samples the condition and the enable of each such property into registers and checks them one cycle later (20 one-bit registers for the 10 properties in `build/pe2_s2/formal/cell_induction/model.smt2`). With k = 1 the hypothesis "the properties hold in step 0" therefore constrains only those sampling registers, i.e. the design state one cycle BEFORE step 0, and says nothing about the state from which the step is taken; a one-step invariant written this way needs k = 2 (the hypothesis at step 1 is the invariant on the state of step 0; the conclusion at step 2 is the invariant on its successor).

**Contingency checks, fixed now.** `cell_induction_k2` and `bound56_induction_k2`: the same harness, defines, assumptions, property counts and time limit (600 s each) as the k = 1 checks, induction depth 2. They are additional, labelled CONTINGENCY in every table, charged to the same solver budget, and do not replace or reinterpret the k = 1 results. Whether k = 2 evidence satisfies the intent of H2-3 is for the review. If a k = 2 check is NOT ESTABLISHED, it is reported as such and no further depth is tried.

**Order.** The Stage 2 stop rule "a counterexample is a discrepancy: stop" concerns a counterexample to an equivalence or control-preservation statement; none exists. The remaining preregistered checks (miters, cone) and the synthesis runs proceed.

## 6. Amendment A-3: one repetition of the failed 64 x 64 W = 48 synthesis run (recorded before execution)

**What happened.** `eng64_w48` (ledger id 155) ended as ERROR after 1,683.8 s at a peak resident memory of 11.76 GB: the Yosys process exited with a non-zero status during `7.19.1 OPT_EXPR` (inside `synth`, after memory mapping) and wrote no error message; the log simply stops. Neither preregistered limit (7,200 s, 20 GB) was reached, so the tool did not end the run and the outcome is not INCOMPLETE. The exit status itself was not recorded (a defect of `tools/pe2_s2.py`, corrected for later runs: the status is now stored). The matched run `eng64_w56` (id 157), the same script with only `W` different, then completed in 4,914.0 s at a peak of 16.24 GB. The record of id 155 and its log `build/pe2_s2/synth/eng64_w48/yosys.log` are preserved unchanged.

**Assessment.** The cause is NOT ESTABLISHED. The larger W = 56 design passed the same pass, so a deterministic defect of the flow on this design is unlikely; an external termination is the likeliest explanation (the volume had about 9 GiB free at the time, with a formal check running beside it; the macOS unified log holds no entry naming the process). This is a tool failure, not a property of the design, and no conclusion about W = 48 is drawn from it.

**Decision.** Contingency (b) of docs/139 section 4 ("one repetition of a run that ended in a documented tool failure") is used, once: job `eng64_w48_rep`, identical sources, parameters, script and limits, new name, charged one run (11 of 12). Contingency (a) does not apply (no run was INCOMPLETE) and the `eng64k16` pair is not run. No further repetition is made whatever the outcome; a second failure is preserved and the 64 x 64 comparison is then reported as W = 56 only.

**A defect of the result record at this scale (no rerun).** At 64 x 64 the `stat` pass prints the NAND count in scientific notation (`1.27E+07`), which the parser of `tools/pe2_s2.py` does not read: the ledger fields `nand2`, `comb_cells`, `ge_*` of id 157 are therefore wrong (they hold the inverter count only). The record is kept as written; the report takes the 64 x 64 combinational count from the log as approximate (NAND 1.27E+07 to three significant figures, inverters exact) and says so. Flip-flop counts and the `ltp` depth are exact. The script is not changed for the repetition, so that the pair stays matched.
