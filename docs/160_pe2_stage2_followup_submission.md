# 160. PE-2 Stage 2 follow-up: submission (dispositions, targeted results, proposals, resource accounting)

> Status: SUBMISSION for the next review, under the owner's decision docs/149 ("PE-2 Stage 2 Review Disposition and Targeted Follow-up Authorization"). **Stage 2 is not a PASS.** PE-1.5 stays CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN; the tag `pe1_5-conditional-closure` = `be36f63` is unchanged. Stage 3 is not started. No production default, normative contract, protected source, historical report or record was changed; nothing was written to `aix-arch`; Architecture B is not adopted. No unused Stage 1 or Stage 2 budget was used. All inherited integration and architecture adoption obligations remain in force.

## 1. Updated Stage 2 disposition (recorded as the owner stated it)

**STAGE 2 — DIFFERENTIAL BASELINE ACCEPTED; STRUCTURAL FEASIBILITY CONDITIONALLY ACCEPTED; FORMAL AND PHYSICAL OBLIGATIONS OPEN.** W = 56, S = 24 remains a candidate; W = 48 remains the production default.

| part | standing after the follow-up |
|---|---|
| differential simulation | 52 of 52 preregistered runs identical: ACCEPTED by the owner as the differential baseline. It does not establish the correctness of the historical baseline |
| register growth, generic synthesis | accepted within their demonstrated scope; the failed 64 x 64 run and its contingency repetition are both preserved; full-scale cell counts remain APPROXIMATE |
| structural feasibility | W = 56 a structurally feasible candidate, CONDITIONAL on the feedback-path timing item |
| T-1 | **OPEN** (the trigger fired). Cause of the generic depth increase identified (docs/154 section 1); timing study proposed, not run |
| H2-3 | **NOT MET** as preregistered (unchanged) |
| the two k = 1 inductions | **NOT ESTABLISHED** (unchanged, preserved) |
| whole-engine formal equivalence | **NOT ESTABLISHED** (three miter TIMEOUTs, not rerun) |
| `control_cone` (Stage 2 record) | **NOT ESTABLISHED** (unchanged); corrected Stage 2.1 check reported separately (section 4) |
| physical frequency, mapped area, timing closure, AC-76 | NOT EVALUATED / not closed; not claimed |
| Stage 1 formal obligation | NOT ESTABLISHED (unchanged) |

## 2. Docker disposition (items 1 of docs/149; evidence docs/144, docs/138)

The third invocation is recorded as **PASS for the repaired, pinned linux/aarch64 regression environment**; the applicable repaired-environment reproducibility gate is satisfied. Both earlier invocations remain FAILED and their logs are preserved. Not claimed: the original image, x86-64, any CI obligation. No fourth invocation was made (ledger: three planned, three results). Exact record: image built from `tools/docker/pe1_5-repro.Dockerfile` on `ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391`; Verilator 5.020, Python 3.11.4, Git 2.43.0, Yosys 0.71 (`5628c13`), Z3 5.5.0, numpy 2.1.3, PyYAML 6.0.2, pytest 9.2.0 (hash-pinned); snapshot `be36f63fb3f98ea52f68995a88927186bb12b0ee`, clean before and after; commands `make lint unit` and `make pe1_5d-reports`, all exit 0; the eight generated PE-1.5 documents reproduced byte for byte with the original report tools (`results/pe1_5_docker/repaired_environment.json`, `ledger.jsonl`, `logs/repaired__*.log`).

## 3. H2-3 proof audit and proposed acceptance-method amendment (docs/150)

The contingency k = 2 inductions were audited on the owner's seven points. Findings: byte-identical model for base case, k = 1 and k = 2 (identical property semantics); base case complete (6 cycles from reset, 2 needed); every assertion in the step; k = 2 is the plain one-step induction in this flow because clocked properties are sampled one cycle late (which is also why k = 1 had to fail); initial state unconstrained in the step; assumptions `a_reset` (reset in the first cycle only) and `a_terms` (at most 128 terms per job; 32,768 for the capacity check), the latter NOT proved against the engine; nonvacuity shown by three covers and a canary. Conclusion: sound proofs of the intended unbounded one-cell properties under those assumptions. **Proposal AM-1** (not applied): accept induction at k >= 2 with a base case of depth >= k on the identical model, all assertions in the step, a cover and a canary, assumptions listed. The original criterion and result are not rewritten.

## 4. Corrected control-cone evidence (Stage 2.1; docs/153)

Method, criteria and checker tests preregistered in commit `dc58fb1` before any design artifact was evaluated; seven checker unit tests, including a control output that depends on the accumulator (through logic, and only through a flip-flop enable), a genuine control difference between the widths, and a blind check, all detected. One execution, post-processing only (0 simulation, solver, synthesis or Yosys runs). **Every criterion holds: ESTABLISHED within its structural scope**, at 4 x 4 (saved selection), 8 x 8 and 16 x 16 (mapped netlists): no accumulator flip-flop and no data-named signal in the fan-in cone of any control output (through flip-flops, including enable, reset and clock pins); the cone's state elements and inputs identical at both widths (417 flip-flops at 8 x 8, 627 at 16 x 16); positive control: the data outputs' cone contains every accumulator flip-flop. Limits: same support is not same function; nothing about data, 64 x 64 or the baseline. **It is not whole-engine functional equivalence**, which stays NOT ESTABLISHED.

## 5. Stage 1 and Stage 2 proof-decomposition plan (docs/152; nothing run)

Part A (Stage 1 interface assertions): prove them on a control abstraction in which the datapath is cut (sound over-approximation, justified as non-spurious by the cone result), with auxiliary queue and row-chain invariants, by induction, at the Stage 1 size and two more; no timeout increases. Part D (Stage 2 equivalence): converter (done, differential), cell (done at the contingency depth), the cell's environment assumption against the engine (open), control equality by structural comparison of the extracted cones instead of a two-engine miter (open), read-out wiring (open), written composition. Proposed budget: 2 solver-hours, at most 600 s per check; not granted.

## 6. Converter proof-domain clarification (docs/151)

`conv_equiv` is a DIFFERENTIAL statement, complete over the whole W = 48 input domain (all 2^48 values, all 2^11 `ebase`, all flag combinations; no assumption); the 56-bit converter is driven with sign-extended values only (2^48 of its 2^56 inputs). It is not independent numerical correctness and not full-range W = 56 coverage. Rounding, overflow, underflow and signed zero are covered differentially only. **AE-1 is not discharged; full legal-range W = 56 converter correctness remains a separate Stage 5 obligation.** The phrase "for every input" in docs/146 and docs/148 is to be read with this domain.

## 7. T-1 timing-feasibility proposal (docs/154; nothing run)

Inspection of the saved cell netlists: the depth into accumulator bit i grows two cells per bit, linearly, identically at both widths up to bit 47: a ripple carry chain. Yosys had mapped the adder with a Brent-Kung template; the area-driven ABC step without a delay target reduced it to a ripple structure. The +13.6 % is therefore a property of that mapping and not a frequency figure. Proposed: matched W = 48 / W = 56 technology-mapped synthesis and static timing, isolated cell first, then converter, then a 4 x 4 array; proxy libraries ASAP7 (primary, predictive 7 nm), FreePDK45 and SKY130 (sensitivity), none on this machine; a clock-period sweep with identical constraints; OpenSTA to be installed (not present); 88 runs proposed. **No N4P claim can follow from any outcome.**

## 8. Cleanup manifest and recovered capacity (docs/155)

Entries A1 to A5 deleted after the final safety check: 1,096 directories, 94,963 files, **36.72 GiB recovered** (free space 27.62 -> 64.34 GiB). The check narrowed A1: 31 trees withheld (16 named in recorded command lines; 15 whose parameter set the present generator does not reproduce). Zero evidence-kind files, zero symbolic links, no open files in the deleted scope; one tree rebuilt in scratch as a rebuildability sample. `build/` was not deleted wholesale; A0 was not approved and not touched (and not enumerated: the capacity was not needed).

## 9. Real-tensor R1 (docs/156 amendment, docs/157 results)

**Run once, inside every limit; results reported as measured, including the unfavourable ones.** Prerequisites met after the cleanup (64 GiB free; pinned revision `b968826d9c46dd6066d109eabc6255188de91218`, Apache-2.0, no credentials; local Metal device, no cloud). The amendment (binary32 AND BF16 comparisons, the double-rounding floor, position against the reference scale; same dot products, same 96 configurations) was committed in `818ad72` before the first forward pass. 249,856 dot products at 16 sites, K = 4,096 and 12,288; independent exact oracle (agrees with the P4.1 model's own exact reference on all 499,712 references).

| variant | correctly rounded binary32 | more than 1 ulp away | largest error (ulp) | BF16 equal to once-rounded BF16 |
|---|---|---|---|---|
| A (normative) | 61,705 of 249,856 (24.7 %) | 137,202 | 149,208 | 249,838 |
| B W = 56 / S = 24, exact references | 249,796 | 11 | 8.75 | 249,855 |
| B W = 56 / S = 24, one bit of slack | 249,499 | 59 | 553 | 249,855 |
| B W = 64 / S = 32, exact | 249,856 | 0 | 0.5 | 249,855 |
| B W = 64 / S = 32, slack | 249,855 | 0 | 0.5 | 249,855 |
| synthetic control, B 56 / 24 | 249,855 | 0 | 1.0 | - |

- **Q-a holds at 16 of 16 sites**: B at 56 / 24 is at least as good as A, in binary32 and in BF16.
- **Q-b FAILS at 4 of 16 sites** (`L0_down_proj`, `L11_up_proj`, `L23_down_proj`, `L35_down_proj`): one bit of reference slack costs up to 553 ulp at S = 24. **Q-c: the reserve W = 64 / S = 32 is indicated at those four sites.**
- B at 56 / 24 with EXACT references is not always correctly rounded on real activations: 60 results at four sites, 52 at `L35_down_proj` (11 beyond 1 ulp).
- The synthetic control shows almost none of this: Gaussian operands understate real truncation.
- BF16: the double-rounding floor is 1 in 249,856; every B variant equals the once-rounded BF16 except that one case; A differs in 18. Measured in this sample only; not a statement that binary32 differences are immaterial.
- **Coverage:** K = 4,096 and 12,288 only; sequences of 93 to 183 tokens. NOT covered: K above 12,288 (K near 30,000), attention products, long context, other layers and operators, a second model. **No model-level accuracy or perplexity claim.** The variants are those of `model/pe2/numerics_p41.py` pe2-n1.0, whose agreement with `aix-arch` `numerics_ref` 2.0 is not established (AE-14). The software evaluation of W = 64 / S = 32 authorizes no W = 64 RTL.
- One infrastructure incident: the first start of the capture failed on an optional package import before the model was loaded; the package was masked for the process and the capture ran. No numerical execution preceded the amendment.

Remaining blockers for R1: none. Open beyond R1: AE-9, AE-10, AE-11, AE-14.

## 10. Architecture evidence obligation register and handoff reply (docs/101 section 10, docs/158)

The handoff `aix-arch` `d6361702ab1766390dd0b243578808e42f2d5e1a`:`docs/70-pe2-evidence-handoff-supplement.md` (blob `95584ecbd167cabb30f0a52f784399440c8d3a67`) was read with `git show`; `aix-arch` was not written to. All 15 AE obligations are in the register, every one OPEN; all 11 conflicts are preserved; none is closed by the stage disposition or by a provisional observation. AE-4, AE-5 and AE-6 are reconciled with the committed evidence (three differences from the provisional observations: the miters TIMED OUT; T-2 is defined on whole engines and did not fire, the converter's +11.2 % being a diagnostic figure; 16 x 16 and 64 x 64 are complete, the latter approximate). The eight proposed future contract resolutions are recorded as proposals; generation wraparound and shared-operand consistency are retained as integration obligations; no encoding, generation width, comparator or telemetry mechanism is frozen; no normative text is amended. The 512 KiB implementation-correlated L1 configuration is reported separately from the 1 MiB architecture target, and the five interface-specific bandwidth definitions are preserved.

For the independent `aix-arch` agent, repository `aix-pe`, branch `main`, at the commit that carries this document: `docs/158_architecture_handoff_reply_v1.md` (reply), `docs/101_pe2_inherited_obligations.md` section 10 (register), `docs/146`, `docs/150`, `docs/151`, `docs/153`, `docs/154`, `docs/157` (evidence).

## 11. docs/87 erratum (docs/159)

Separately versioned; docs/87 not edited. Exact sum of the eight recorded durations 271.5; the historical 271 came from left-to-right binary64 addition in Python 3.11 (271.49999999999994); the intended policy, read from the generator, is the total to the nearest integer; under the deterministic policy (exact decimal sum, ties to even) the corrected value is **272**, as it is under ties-away and under every summation method except the historical one. One cell in all nine generators' output is affected. The fixed regression still reproduces 271 and must.

## 12. CI disposition

**NO RESULT — ACCOUNT BILLING REFUSAL**, unchanged; no job was triggered. Refusal message (run 49992442545, commit `0df8b44`): "The job was not started because recent account payments have failed or your spending limit needs to be increased. Please check the 'Billing & plans' section in your settings". The eight commits recorded in docs/148 as pushed without CI: `d00d692`, `5849034`, `7f70fe8`, `c38022f`, `242192d`, `35ded4a`, `0064976`, `7bacf27`. Pushed without CI since, also with `[skip ci]`: `eec3eb9`, `37fbddb`, `818ad72`, `dc58fb1`, `b0d20a5`, and the commit(s) carrying this document. Required after the administrator confirms billing restoration: a separately identified CI invocation on the candidate revision (the head of `main` then). Local unit tests and the Docker regression are not CI evidence.

## 13. Independent resource accounting

| activity | authorized | used |
|---|---|---|
| Docker regression invocations | no fourth | 0 in this follow-up (3 of 3 before) |
| Stage 2.1 control-cone evidence check | exactly 1 execution; no simulation, solver or synthesis | 1 execution (59.5 s, post-processing); 0 / 0 / 0; 0 Yosys runs |
| H2-3 audit, converter clarification, proof plan, T-1 proposal | documents; existing artifacts only | 0 runs of any kind (one read-only analysis of two saved cell netlists) |
| monolithic miters | not to be rerun | not rerun |
| storage cleanup | entries A1 to A5 after the safety check | 5 entries, 36.72 GiB; one compile-only rebuild of a sample tree in scratch (nothing executed) |
| real-tensor R1 | docs/141 limits | 1 model family; 4 layers; 8 sequences (93 to 183 tokens, limit 512); 96 of 96 configurations; 249,856 of 250,000 dot products; download 16.40 GB of 25 GB; peak storage 16.53 GB of 60 GB; 14.4 s of local GPU forward passes of 4 GPU-hours (the configurations ran on the CPU, 528 s); no cloud |
| Stage 1 and Stage 2 budgets | none carried forward | none used |
| simulation runs, solver time, synthesis runs in this follow-up | 0 | 0 |

## 14. Decisions requested

1. Acceptance-method amendment AM-1 (docs/150), and with it the standing of the two cell statements.
2. Authorization and budget for the proof-decomposition plan (docs/152), or changes to it.
3. Authorization, library choice and budget for the T-1 timing study (docs/154), or an explicit acceptance of the risk; installation of OpenSTA.
4. Whether the 31 withheld simulator trees and entry A0 should be examined further (no capacity need at present).
5. AE-14 (model agreement with `aix-arch` `numerics_ref` 2.0): authorization, since R1 is otherwise not citable against reference 2.0. And how the R1 findings (Q-b failing at four sites; W = 64 / S = 32 indicated there; real activations harsher than synthetic) are to be carried into the architecture review, given that only W = 56 has structural evidence.
6. Whether the report generators should move to the deterministic aggregation policy (a separately versioned tool change).
7. CI: billing; then the explicit run.
8. Still open from earlier reviews: the Stage 1 formal obligation; independent review of the OB-2 / OB-3 composition; the AC-70 amendment; OB-8 as a PE-2 integration entry gate.
