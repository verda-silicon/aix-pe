# 134. PE-2 Stage 2: preregistration and physical-feasibility methodology (NOT RELEASED; nothing run)

> Status: PREREGISTRATION FOR REVIEW. **Stage 2 is not released; no Stage 2 run, RTL or synthesis exists.** Reserved budget (owner, docs/131 item 5):
> 64 simulation runs, 4 solver-hours, 12 synthesis runs, subject to the Stage 1 review and explicit release. Stage 2 is an isolated, reversible
> physical-feasibility investigation of accumulator widening. It does NOT adopt architecture B: no product-wide accumulation, no continuation, no
> metadata consumption, no sequencer behaviour, no default change, no W = 64.

## 1. Scope and how it stays reversible

| | |
|---|---|
| question | what does W = 56 instead of 48 cost in the matrix engine, at S = 24 and unchanged single-job semantics? |
| change under study | the accumulator width only. `W` is already a parameter of `mx_stream`, `mx_cell` and `win2f32`, and by reading the RTL nothing but the accumulator, the sign extension of the term, the read-out wires and the converter depends on it. **First step of Stage 2: instantiate the UNMODIFIED pinned sources with `W = 56`.** If they elaborate and pass, Stage 2 needs NO RTL change at all and is reversible by the parameter. If something does not scale with W (a hidden literal), that finding is reported and the stage STOPS for review before any source is edited |
| not in scope | anything of docs/114 other than width: references, `kpos`, ownership across jobs, flush; the feeder; the L0; S |
| isolation | the Stage 1 set-ups (engine bench; observer harness); nothing of `rtl/l1`, `rtl/sys`, DMA, ownership or descriptors; the environmental assumptions E-1 to E-5 of docs/132 unchanged |

## 2. Simulation (64 runs)

| block | runs | what | criterion |
|---|---|---|---|
| T2-A | 44 | the 44 Stage 1 runs with `W = 56` | PASS on every run (bit-exact against the reference model, which does not depend on W for single jobs), AND the bench's counters and the sha256 of the event and per-cycle files IDENTICAL to the Stage 1 records at W = 48: cycle identity and result identity, run by run |
| T2-B | 8 | directed single jobs at the edge of the 48-bit window: K = 128 products of the largest magnitudes with one sign (the accumulator near 2^47) at 8 x 8 with KMAX = 128, at W = 48 and at 56, four patterns each | identical results at both widths and against the reference model (no overflow at 48 by construction: the bound is what is being exercised) |
| reserve | 12 | development, failures, reruns | counted |

**H2-1:** zero numerical mismatches, zero cycle differences, zero protocol errors. One mismatch stops the stage.

## 3. Formal (4 solver-hours; 3,600 s per check; a timeout is not rerun)

| check | what | criterion |
|---|---|---|
| the Stage 1 observer checks f1 to f5 with `W = 56` | the interface guarantees at the wider width | as Stage 1 |
| cell invariant, per cell, W = 48 and 56 | with a ghost count n of terms accumulated since `first`: \|acc\| <= n x 65,025 x 2^24 (inductive, one cell, free inputs) | inductive at both widths: with n <= 128 the bound is below 2^47, i.e. no overflow at W = 48, and below 2^55 for n <= 32,768 at W = 56 |
| converter | `win2f32` at W = 56 against W = 48 on inputs that fit 48 bits (sign-extended): identical outputs (a combinational equivalence) | proved, or the differing input reported |

## 4. Synthesis (12 runs): matched comparisons

Flow: the repository's existing generic flow (`synth/`: Yosys, the generic test library, `ltp` for the longest path in NAND2-equivalent levels, cell
and flip-flop counts, generic cell area) and the word-level path attribution of `synth/critpath.py`. Same script, same options, same constraints for
both widths; only `W` differs.

| # | scale | W = 48 | W = 56 |
|---|---|---|---|
| 1, 2 | one `mx_cell` | x | x |
| 3, 4 | engine 8 x 8, KMAX = 128 | x | x |
| 5, 6 | engine 16 x 16, KMAX = 128 | x | x |
| 7, 8 | engine 64 x 64, KMAX = 128 | x | x |
| 9, 10 | one `win2f32` converter | x | x |
| 11, 12 | contingency: a rerun after a tool failure, or, if 64 x 64 does not complete, the largest size that does at both widths (decided and recorded before it is run) | | |

If a 64 x 64 synthesis does not complete within the machine's limits, that is reported as it is (a result), and the 64 x 64 column stays OPEN;
no smaller size is presented in its place.

**Reported for every pair.** Flip-flop count (total, accumulator); cell count and generic cell area (the AREA PROXY); longest register-to-register
path in NAND2 levels with its start point, end point and operator sequence, specifically: the accumulator FEEDBACK path (multiplier -> alignment ->
negation -> W-bit add -> accumulator), the converter path (accumulator -> negation -> leading-one search -> shift -> round -> output), the read-out
selection (accumulator -> row multiplexer -> converter input); the logic depth of each of these separately even when it is not the longest.

**What will and will not be claimed.**

| evidence | claim allowed |
|---|---|
| NAND2-level depths and generic cell area from the existing flow | relative differences between W = 48 and 56 in THIS flow: "the accumulator feedback path is x levels at 48 and y at 56", "generic area + z %" |
| | **NOT:** a clock frequency, a frequency degradation in percent of a real process, or an area in a real technology. The flow has no technology library with timing: there is no credible technology-mapped evidence in this repository |
| consequence for the owner's review targets | "frequency degradation at most 5 % / 10 % or more" CANNOT be evaluated from this flow: the physical-timing question stays OPEN and is reported as open. The depth ratio of the longest path is reported as an indicator only. "Compute-engine area increase at most 10 %" is evaluated on the generic-area proxy and labelled as such |
| AC-76 | not closed: this is isolated-engine evidence in a generic flow, not the full-scale subsystem path attribution |

## 5. Hypotheses, review triggers, stop conditions

H2-1 (section 2). H2-2: the pinned sources elaborate and pass at W = 56 without any edit. H2-3: the accumulator feedback path grows by at most the
depth of 8 more adder positions in this flow and is, or is not, the engine's longest path (reported either way). H2-4: generic area of the engine
grows by less than 10 % (static expectation from docs/125: +8.8 % of the cell's flip-flops). Review triggers as the owner set them (docs/131 item 5).
Stop: any mismatch; any source that must be edited; a budget that would be exceeded.

## 6. Deliverables at the Stage 2 review

Manifests and ledger of every run; the identity table against Stage 1; proof records; the paired synthesis tables with path attributions; the list
of what stayed open (physical timing; 64 x 64 if not completed; AC-76).
