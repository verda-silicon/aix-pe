# 188. PE-2: corrected formal dispositions (TW = 8 restriction), and the minimal TW = 10 verification plan

> Status: **DISPOSITION RECORD and a PLAN** under the owner's decision docs/187 (items 1, 2, 4). The dispositions are the owner's; the plan is the implementer's proposal for "the first subsequently authorized applicable formal budget" and is **NOT authorized, NOT preregistered and NOT executed**. Nothing was run for this document. No earlier document, ledger, manifest, tool or harness is edited; where an earlier disposition is revised, the revision is stated here and in the register (docs/101 section 15) and the earlier text stands as the record of what was said then. This document supersedes docs/182 sections 3 and 7 where they say "not recorded"; docs/182 sections 1, 2, 4, 5, 6 stand.

## 1. Stage 1 formal obligation (S1-F)

| | |
|---|---|
| disposition (owner, docs/187 item 1) | **CLOSED, within its original, correctly labelled configuration scope:** the sixteen Stage 1 interface assertions on `mx_stream` in isolation at 4 x 4, KMAX 4, NC 2, default NCB / CARB / NBW, TW 4, first-cycle and free reset, under the Stage 1 environment assumptions. Established by composition (docs/182 section 2) |
| the review it rests on | two reviewer agents, accepted by the owner "for the current engineering-review purpose" |
| **recorded limits of that review** | **the reviewers are instances of the same model family as the author of the observer, the wiring tool and the documents. No independent HUMAN review has been performed. No independent TOOLCHAIN validation has been performed:** every result rests on one Yosys 0.71 flow, its SMT back end, z3, and the repository's own structural signature tool; nothing was re-elaborated or re-solved by the reviewers or by a second tool |
| preserved with the closure | review A's seven minor findings and seven notes (docs/181 section 2; docs/182 section 2), among them: models built before the preregistration commit and reused from cache; no nonvacuity evidence for the forward correspondence outside the original configuration; the signature tool ignores register initial values; the free-reset base case of the restated set is an argument, not a ledger record; included files absent from manifests |
| corrected interpretation, preserved | the cover `c_rst_midjob` reached at step 2 does NOT witness a reset interrupting an accepted job. The readings "a reset in mid job" (docs/133 section 4.1) and "the reset hitting a busy engine" (docs/176) are withdrawn. HF-2 stays met as preregistered (the cover was reached as written); the free-reset induction does not depend on it |
| historical records, unchanged | `f1_bmc`, `f4_reset_bmc`, `f6_induction`, `s1abs_bmc_d20`: TIMEOUT. `ghost_4x4k4`: NOT ESTABLISHED. HF-1 was not met by the preregistered checks and is not relabelled |
| not done, by instruction | Stage 1 is not reopened; no formal execution |

## 2. Compositional equivalence W = 48 / W = 56 (AE-4)

**Recorded (owner, docs/187 item 2):**

> **CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4, 16x16 AND 64x64 WITH TW=8, UNDER STATED ASSUMPTIONS AND VALIDATED DOMAINS.**

| | |
|---|---|
| revision of the earlier disposition | the disposition of docs/175 item 3, "CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4 AND 16x16 UNDER STATED ASSUMPTIONS", **is revised by the owner to carry the TW = 8 restriction** and is absorbed into the statement above. docs/175 and docs/101 section 13 are not edited; they are to be read with this revision |
| **TW = 8 is not the candidate's tag width** | the PE-1.5 candidate configuration has **TW = 10** (`spec/pe1_5/candidate_configuration.yaml`). TW = 8 is the default of `mx_stream`. The configuration of the statement is "the candidate configuration's engine parameters EXCEPT the tag width" |
| **TW = 10 candidate equivalence** | **NOT ESTABLISHED** |
| whole-engine (monolithic) equivalence | NOT ESTABLISHED; `jlc_ind_64x64k128` and the three whole-engine miters remain TIMEOUT; not rerun |
| the job-length invariant at 64 x 64 | accepted (docs/180 item 2), its controller-to-row composition reviewed without defect (docs/181 section 3). **Its tag-width independence is preserved as an ARGUMENT with one piece of static evidence:** in the 64 x 64 base model the tag inputs feed no cell and no tag register survives the cone reduction (the reviewer's inspection of the built model). That inspection was made at 64 x 64 only; at 4 x 4 and 16 x 16 the same follows from the same source and recipe by reading, not by an inspection on record. It is not a result at TW = 10: no model was ever built at TW = 10 |
| not generalized | no other tag-dependent premise is extended to TW = 10 by argument (section 3) |

**Stated assumptions and validated domains of the statement** (docs/182 section 3, adopted by the owner's acceptance of option (i)):

| | |
|---|---|
| configuration | NC 2, NCB 1, CARB 1, NBW 2, PART 1, AW = KMAX, NAW 1, **TW 8**; sizes 4 x 4 (KMAX 4), 16 x 16 and 64 x 64 (KMAX 128); W in {48, 56}; S = 24 |
| environment | the full shape contract at `start` (1 <= k <= KMAX; 1 <= m <= R, R / 2 in SPLIT and for partition 1; 1 <= n <= C): **IO-K, OPEN**. Registered `out_ready`; the engine in isolation; clock-aligned reset |
| arithmetic domain | at most 128 terms per job per cell; the converter DIFFERENTIALLY only and on sign-extended 48-bit inputs only (docs/151). **Full-range W = 56 converter correctness (AE-1) is not part of it** |
| kind of evidence | P1 (control identity and refinement) and P4 (interconnect, read-out) are STRUCTURAL checks; P2 (job length), P3 (cell), P5 (converter) are solver results; the step from P1 to P5 to equal result words is a WRITTEN argument, machine-checked at no size; non-interference of the job-length instrumentation is machine-checked at 4 x 4 default parameters only; no cover or canary at 64 x 64 |
| not covered | TW = 10; any other size, KMAX or parameter set; Architecture B persistent accumulation; W = 64 / S = 32 |

## 3. Which properties depend on the tag width

In `mx_stream.v` the parameter TW sizes exactly: the inputs `tag0`, `tag1`; the staging registers `ptag[0:1]`; the job-slot registers `stag[0:3]`; the outputs `out_tag`, `out1_tag`. A tag is carried from `start` to the rows of its job; by reading, no control decision reads a tag. `mx_cell.v` and `win2f32.v` do not have the parameter at all. The classification below is by reading of the sources and of what each check's model contains; **"independent" is a claim that needs evidence wherever it is used for TW = 10**, and the plan of section 4 says which evidence.

| premise or result | records (at TW = 8 or 4) | depends on TW? | why | standing for TW = 10 |
|---|---|---|---|---|
| P3 cell: W = 56 accumulator is the sign extension of W = 48, equal flags and pipeline, across resets | `cell_base`, `cell_induction_k2`, `cellrst_*`, `b56rst_*` | **NO: module-level; `mx_cell` has no TW** | the model is the cell alone | holds as it stands; nothing to rerun |
| P5 converter, differential, sign-extended inputs | `conv_equiv`, `conv_cover`, `conv_canary` | **NO: module-level; `win2f32` has no TW** | the model is the converter alone | holds as it stands |
| cell-control correspondence of the abstraction | `cellctl_base`, `cellctl_ind` | **NO: module-level** | cell stub against the cell | holds as it stands |
| P2 job-length invariant | `jlc_*` at 4 x 4 and 16 x 16; `jd_*` at 64 x 64 and 4 x 4 | **NO by argument:** the `jl_*` properties read enables, valid / first flags and the ghost term counters; tags reach none of them | inspected on the built 64 x 64 model only | **to be CONFIRMED structurally at TW = 10 before it is relied on** (plan, TWP-2). Not rerun unless the confirmation fails |
| everything at the ORIGINAL Stage 1 configuration | `s1inv_*`, `*_d4x4k4`, `refd_4x4k4`, `envneg_4x4k4` | n/a | TW = 4 is that harness's own parameter; S1-F's scope | not concerned |
| **P1** control identical at W = 48 and W = 56; concrete control = abstraction | `idnc_*`, `ref_*` | **YES** | the control closure contains `ptag`, `stag` and the tag outputs; their width is part of the compared structure | **NOT ESTABLISHED at TW = 10** (plan, TWP-1) |
| **P4** interconnect identical, read-out bit-uniform, equal converter side inputs | `xc2_*` | **YES** | the compared netlist carries the tag path beside the rows | **NOT ESTABLISHED at TW = 10** (plan, TWP-1) |
| Stage 1 assertions at these parameters (supporting; not a premise of the equivalence) | `s1c_*` | **YES** for `g_tag0`, `g_tag1` and the ghost tag queue; the other fourteen assertions read no tag, but they were proved in one model with the tag-dependent ones | the restated set is proved jointly (twenty invariants) | NOT ESTABLISHED at TW = 10 (plan, TWP-3, supporting) |
| Stage 1 correspondence at these parameters (supporting) | `env_c*`, `samp_c*`, `eq_*_c*`, `fwd_*_c*` | **YES** | ghost queue `qt` of width TW on both sides | NOT ESTABLISHED at TW = 10 (plan, TWP-3, supporting) |
| the written composition step | docs/171 7.6, docs/176 8.4 | no | it speaks of result words | unchanged; still an argument |

## 4. Minimal TW = 10 verification plan (PROPOSED; not authorized; nothing executed)

**Purpose:** to be able to replace "WITH TW=8" by the candidate configuration in the statement of section 2 at the three sizes, with the smallest set of checks, and to stop mislabelled configurations from recurring. **It is not a rerun of the 193 checks of docs/176 or of the earlier ledgers.**

**Precondition (docs/189):** the configuration every check runs at is RESOLVED from `spec/pe1_5/candidate_configuration.yaml`, every engine parameter, by the pre-execution consistency check CP-3; the resolved parameter set and its hash are in each manifest. A check whose resolved parameters differ from the candidate file in any engine parameter is not labelled "candidate".

Tiers are named TWP-1 to TWP-3 (not to be confused with the timing trigger T-1).

| tier | check (new names; none reuses an existing name) | sizes | kind | recorded cost of its TW = 8 counterpart | acceptance |
|---|---|---|---|---|---|
| **TWP-1 required** | `idnc10_*`: control network identical at W = 48 and W = 56 | 4 x 4 K4, 16 x 16 K128, 64 x 64 K128 | structural, no solver | 0 solver-seconds each | identity, as `idnc_*` |
| **TWP-1 required** | `ref10_*`: control closure of the concrete engine = the abstraction's | the same three | structural | 0 | as `ref_*` |
| **TWP-1 required** | `xc210_*`: interconnect, read-out, converter side inputs | the same three | structural | 0 | as `xc2_*` |
| **TWP-2 required** | `twi_*`: the job-length base model built at TW = 10 has the same structural signature as the one built at TW = 8, and no element of the tag path (`tag0`, `tag1`, `ptag`, `stag`, `out_tag`, `out1_tag`) lies in the cone of any `jl_*` property | the same three | structural | new check; no counterpart | both conditions. **If it holds, `jlc_*` and `jd_*` transfer to TW = 10 without any solver run. If it fails at a size, P2 is NOT transferred there** and the fallback below is requested separately |
| TWP-1 negative control | `idnc10neg_4x4k4`: the structural comparison with one side deliberately built at TW = 8 must report a difference | 4 x 4 | structural | as `envneg_4x4k4` | difference found |
| **TWP-3 supporting** (not a premise of the equivalence) | `s1c10_base`, `s1c10_ind`, `s1c10_ind_rst`, one cover run | 64 x 64 K128 only | solver | 1.1 + 8.1 + 12.2 s at TW = 8 | established; covers reached |
| TWP-3 supporting | `fwd10_base`, `fwd10_ind`, `fwd10_ind_rst` and one canary of the forward correspondence | 64 x 64 K128 only | solver | 0.6 + 1.4 + 1.7 s at TW = 8 | established; canary found (this also answers review A's finding F2 at one candidate size) |

| limit | proposed value |
|---|---|
| checks | 13 structural (TWP-1, TWP-2, control) + 8 solver (TWP-3) = 21, against 193 |
| solver time | TWP-1, TWP-2: 0. TWP-3: a cap of 300 solver-seconds in total, 120 seconds per check (the TW = 8 counterparts sum to about 25 s). Structural checks at 64 x 64 take minutes of elaboration wall time, not solver time |
| simulation, synthesis, functional RTL change | zero |
| fallback, NOT part of the plan | only if `twi_*` fails at a size: P2 at that size at TW = 10 (recorded TW = 8 costs: under 1 s at 4 x 4; about 239 s at 16 x 16; 1,015 s at 64 x 64 by the per-row decomposition). It would need its own authorization |
| rules | as before: preregistered and committed before execution; a timed-out check is never rerun; no name reused; unfavourable results preserved; `rtl/` unmodified; the default of `mx_stream` (TW = 8) untouched |

**Deliberately NOT in the plan, and why:** the cell, converter and cell-control proofs (module-level; no TW); the job-length solver checks (conditional on TWP-2 only); every check at the original Stage 1 configuration (not the candidate; S1-F is closed in its own scope); 8 x 8 (not a size of the equivalence statement); the Stage 1 supporting checks at 4 x 4 and 16 x 16 (one candidate size is enough for a supporting result; more adds nothing to the equivalence); the monolithic proofs and whole-engine miters (forbidden).

**What the plan would support if every TWP-1 and TWP-2 check is established:** the statement of section 2 at 4 x 4, 16 x 16 and 64 x 64 for the candidate's engine parameters including TW = 10, with every other assumption and domain restriction unchanged. It would not make the composition a single machine-checked theorem, would not discharge IO-K, and would say nothing about AE-1.

## 5. Unchanged by this document (owner, docs/187 item 4)

B56/S24 is the selected design direction; B64/S32 the numerical reserve; Architecture A normative; W = 48 the production default; Stage 2 research complete and conditionally accepted, not PASS; no budget exists. AE-14 PARTIAL with its software-agreement component closed (docs/182 section 4). AE-1, IO-K, T-1 target-technology feasibility and AC-76 OPEN.
