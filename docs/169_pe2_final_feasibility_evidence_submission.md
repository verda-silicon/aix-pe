# 169. PE-2 final feasibility evidence: submission

> Status: SUBMISSION for the next review, under the owner's decision docs/161 ("PE-2 Targeted Follow-up Review and Final Feasibility Evidence Authorization"). **Stage 2 remains conditionally accepted, not PASS.** W = 48 remains the production default; Architecture A remains normative; Architecture B is not adopted. Stage 3 is not started. No normative contract, production default, protected source, historical record or the tag `pe1_5-conditional-closure` (`be36f63`) was changed; `aix-arch` was read only. No unused prior budget was used. Every failed and inconclusive attempt is preserved.

## 1. AM-1 disposition and conditional cell-proof evidence (docs/162)

AM-1 is recorded as approved. The two audited k = 2 one-cell proofs (cell sign-extension equivalence for jobs of at most 128 terms; one-cell capacity for 32,768 terms) are recorded as ESTABLISHED UNDER THEIR STATED ASSUMPTIONS; the at-most-128-terms assumption is carried with them as an open engine-level obligation. The Stage 2.1 control-cone evidence is recorded as accepted at 4 x 4, 8 x 8 and 16 x 16. Unchanged and preserved: H2-3 NOT MET; both k = 1 inductions NOT ESTABLISHED; the Stage 2 `control_cone` record NOT ESTABLISHED; the miters TIMEOUT and not rerun. No unconditional cell-to-engine composition and no whole-engine equivalence is claimed.

## 2. Engine job-length invariant and proof-decomposition results (docs/163)

Budget: **2,538.1 of 7,200 solver-seconds; longest check 1,800 s (a timeout).** 38 checks recorded. Two amendments were recorded before the checks they concern, after first attempts failed on a harness guard and on defective comparison recipes (all failures preserved).

| priority | result |
|---|---|
| engine enforcement of the 128-term assumption | **Job-length invariant ESTABLISHED BY INDUCTION** on the control abstraction at 4 x 4 (KMAX 4 and 128) and 8 x 8 (KMAX 128), reset first-cycle and free: no cell accepts a non-first term once KMAX terms have been accepted since `first`. **The engine does NOT enforce k <= KMAX at `start`**: the cell proofs' assumption is discharged against the engine's control and REPLACED by that acceptance assumption, which stays OPEN (new register entry IO-K) |
| soundness of the control abstraction | by construction (cells' and converter's data free; the cell's valid / first registers kept and shown equal to the real cell's at both widths); structurally exact: no free value reaches a control output or a property; the instrumentation drives nothing |
| Stage 1 control invariants | **the sixteen interface assertions ESTABLISHED BY INDUCTION** on the control abstraction at 4 x 4, KMAX 4, with ten invariants per partition, on the first invariant set (reset first-cycle and free; covers; canary). With the unmodified Stage 1 harness: 16 cycles with free reset ESTABLISHED (660 s); **20 cycles from reset TIMEOUT (1,800 s), preserved.** The assertions are restated inside an instrumented copy (identity by inspection). The original Stage 1 records are unchanged; whether S1-F is discharged is the owner's decision |
| control preservation W = 48 / W = 56 | **ESTABLISHED by identity of the control network at 4 x 4, 8 x 8, 16 x 16 and 64 x 64 (KMAX 128)**: same expression graph over the same inputs and named state, no free value; hence equal control and status outputs in every cycle, unbounded. This is control preservation, not arithmetic or functional equivalence |
| cell and converter composition | CONDITIONAL, NOT CLAIMED. Premises: control equal (established); at most 128 terms per cell (established given k <= KMAX at acceptance); cell sign extension (accepted proof); **read-out selection in context: NO machine-checked evidence**; converter (differential proof). Whole-engine equivalence stays NOT ESTABLISHED |
| scale applicability | control identity to 64 x 64; job length to 8 x 8; Stage 1 assertions at 4 x 4 only. No parametric proof |
| interface and transaction level | same acceptance, completion, handshake, row, last and tag sequences at both widths (from control identity); result data per transaction conditional as above |

## 3. AE-14 agreement results (docs/165)

113 of 120 configuration executions (96 R1, 16 directed, 1 development; no failure). R1 inputs reproduced exactly; no new sample, download or capture. **All 96 R1 configurations are bit-identical between `model/pe2/numerics_p41.py` (pe2-n1.0) and `aix-arch` reference 2.0 (commit `7c0ae46a54de9aa15359826a5c056bc6af00823c`), in binary32 and BF16: 1,499,136 comparisons; the oracles agree on all 249,856 references.** Directed cases agree on partition, order, ties, specials, dynamic range, slack range and maximum accumulation. **AE-14 is NOT closed**, for two recorded differences: (a) architecture A, single block, negative result underflowing to zero: pe2-n1.0 returns +0, the reference and the exact value -0 (45 directed results; R1 unaffected, every R1 product has more than one block); (b) invalid statuses: pe2-n1.0 has no reference-format, K-extent or missing-reference semantics and returns a value (with a flag) for an underestimated reference where the reference has no result. Nothing was changed in either model.

## 4. T-1A mapped timing and area (docs/166): PROXY LIBRARY, not N4P

20 of 24 executions (4 cell done; 8 engine failed in the runner's script before any mapping; 8 repetitions done; accounting in docs/166 section 6a). Yosys 0.71 / ABC; OpenSTA 3.2.0 (pinned image); ASAP7 RVT, TT 0.7 V 25 C, BSD 3-Clause, pinned files; no wires, ideal clock, one corner.

| | W = 48 -> W = 56 |
|---|---|
| accumulator feedback path | cell: 995 -> 1,120 ps (+12.5 %, timing profile), 1,098 -> 1,257 ps (+14.4 %, area profile); engines, timing profile: +10.5 % (8 x 8), +9.3 % (16 x 16). **Slower in every mapping; not the critical path in any** |
| cell minimum period | +9.5 % (timing profile: inside the 5 to 10 % reassessment band); +10.5 % (area profile: just above 10 %) |
| reduced-engine minimum period, timing profile | -1.1 % (8 x 8), -2.6 % (16 x 16): unchanged within mapper noise; worst path is drain control to `out_data` |
| read-out and converter path (accumulator to `out_data`), timing profile | -0.6 %, -2.5 % |
| area | cell +4.9 % / +6.3 %; engines +3.3 to +4.6 % (KMAX 16); flip-flops +8 per cell exactly |
| area-profile timing at engine level | NOT USED: unbuffered high-fan-out control nets dominate (16 to 65 ns artefacts); reported, excluded from the comparison |

**W = 64 / S = 32: NOT EXECUTED.** `S` is hard-coded in `mx_cell`; an S = 32 cell needs a functional RTL modification, so that part stopped as instructed. Proposal (not done): an S-parameterized feasibility cell proved identical to the pinned cell at S = 24 before mapping, or W = 64 / S = 24 as a feedback-adder proxy. **T-1 and AC-76 stay OPEN; physical targets NOT EVALUATED for the target technology.**

## 5. W48 / W56 / W64 comparison

docs/166 section 7.5 and docs/164 section 5. In short: W = 56 is a parameter change with measured structural and proxy-timing cost and a large binary32 gain over A that is sensitive to one bit of reference slack at four real sites; W = 64 / S = 32 removes that sensitivity in the sampled binary32 results, has the SAME BF16 mismatch count as W = 56 (1 of 249,856, the double-rounding floor), is not a parameter change, and has no physical evidence at all. Neither is frozen; the default is W = 48.

## 6. Updated R1 numerical interpretation (docs/164)

R1 accepted within its coverage (K = 4,096 and 12,288; 93 to 183 tokens). Q-a met at 16 sites; **Q-b failed at four sites and is recorded as failed**. Recorded: W56/S24 with exact references materially better than A in binary32; one bit of slack can produce substantially larger errors at particular real activation sites; W64/S32 materially improves the sampled binary32 results; all tested B variants have the same observed BF16 mismatch count. The scipy import failure and the process-local mask are in the execution provenance. By AE-14's R1 block the R1 numbers are also those of reference 2.0 on the same operands; the R1 model is not claimed equivalent to the reference (section 3). No model-level, long-context or K-near-30,000 inference.

## 7. Working-set and region-granularity handoff (docs/167)

Reply to `aix-arch` docs/83 (commit `7c0ae46a`, blob `6ff89d09d3ae0b8bfff7baebe1a6fbf48f53707d`), from committed `aix-pe` content only, with evidence classes; drafted by a delegated read-only pass and reviewed. Contents: storage classes of the candidate (L1 512 KiB implementation-correlated, kept apart from the 1 MiB architecture target; L0 256 KiB; dedicated engine storage); WS-1 to WS-12 with bytes, owner, allocation, release and region-entry use, many honestly NOT SPECIFIED; authorization-region semantics of the approved ownership contract (whole-region seal and release; one writer port; token = entry and 4-bit generation, a bounded detector); AR-1.1 to AR-1.9 from the PE side; answers to the four questions. The architecture model's 32 to 64 KiB FFN working set is NOT adopted as a PE requirement. L1 capacity, the 8-entry region table and the generation width are unchanged. Preserved as OPEN: generation wraparound, stale-reference prevention, residency progress, ordered-reduction progress; model-level progress evidence closes no PE RTL obligation. Three corrections to the request's reading are recorded there (the ownership contract is approved, not proposed; the candidate's transaction profile is 2 in flight / 4 credits; a clause-name clash).

## 8. Report-generator migration (docs/168)

`tools/report_agg.py` version 1.0 (exact decimal sums, one rounding, ties to even); four unit tests (the docs/87 tie in every order, exact half-way cases, order and interpreter independence, refusals). The two PE-2 generators are migrated and their documents regenerate byte-identical. The PE-1.5 generators and the closure package are untouched; no Docker invocation.

## 9. Updated architecture obligations (docs/101 section 11)

All AE obligations remain OPEN. Evidence added to AE-4, AE-5, AE-6, AE-14 as above. New entries: **IO-K** (k <= KMAX at acceptance: the engine does not check it) and **AR-1** (region mapping, from `aix-arch` docs/83). Generation wraparound, shared-operand consistency, residency and ordered-reduction progress preserved.

## 10. Storage and CI

Storage: the A1 to A5 cleanup and manifest stand as accepted; the 31 withheld trees are preserved; A0 untouched; no further cleanup. `build/` holds 45 GB, of which 16.5 GB is the R1 model cache from the previous activity; new in this activity: the ASAP7 library files, mapped netlists and timing logs, proof models and the extracted reference (a few GB in all, not version-controlled), and a 0.7 GB container image; 61 GiB are free.

CI: **NO RESULT — ACCOUNT BILLING REFUSAL**, unchanged; nothing was triggered. Commits pushed without CI since docs/160 (all `[skip ci]`): `01bd0a5`, `badaf02`, `a0e91f5`, `ee9ec62`, `fd0919e`, `35f5a27`, `364137d`, `495c298`, `649512e`, and the commit carrying this document; the earlier ones are listed in docs/148 and docs/160. After billing is restored: the candidate revision would be the head of `main` at that time and the workflow the repository's existing CI workflow; both to be submitted for explicit release before any run.

## 11. Independent resource accounting (nothing carried from any earlier budget)

| activity | authorized | used |
|---|---|---|
| proof decomposition | 7,200 solver-s; 1,800 s per check | 2,538.1 s; longest 1,800.0 s; 26 solver checks, 12 structural (no solver) |
| AE-14 | 120 configuration executions (96 + 16 + 8); 250,000 existing samples | 113 (96 + 16 + 1); 249,856 existing samples; CPU only |
| T-1A | 24 mapped-synthesis / STA executions | 20 (4 + 8 failed + 8 repetitions); W = 64 not executed |
| real-tensor capture, model download, GPU | none | none |
| RTL simulation; generic synthesis campaigns; Docker regression | none | none |
| monolithic miters | not to be rerun | not rerun |
| storage cleanup | none further | none |

## 12. Decisions requested

1. Whether the induction result on the control abstraction discharges the Stage 1 formal obligation (with its stated qualifications), and whether JL and S1 should be extended to larger sizes and the restated assertions tied to the harness by a check.
2. Authorization of the one missing composition premise (read-out selection in context, a combinational check), and where IO-K (k <= KMAX at acceptance) is to be enforced and verified.
3. AE-14: whether R1 may be cited against reference 2.0 on the strength of the 96 identical configurations; whether pe2-n1.0 is to be corrected (single-block zero sign) and extended (validity statuses) as a new version, or replaced by the reference.
4. T-1 disposition given the proxy results; and for W = 64 / S = 32, which of the two proposed feasibility routes, if any.
5. Width candidates: whether the reference-slack question (AE-11, AE-12) should be settled before more is spent on W = 64.
6. CI: billing; then release of a named revision and workflow.
7. Still open from earlier reviews: independent review of the OB-2 / OB-3 composition; the AC-70 amendment; OB-8 as a PE-2 integration entry gate; AE-1 (Stage 5).
