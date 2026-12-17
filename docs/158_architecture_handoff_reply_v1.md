# 158. Architecture handoff reply, version 1: `aix-pe` to the `aix-arch` owner, on `aix-arch` docs/70

> Status: HANDOFF REPLY, version 1 (docs/149 item 9). For the independent `aix-arch` session and its owner, to be read from this repository at a pinned commit (docs/160 gives it); **nothing was written to `aix-arch`**, whose branch, untracked directories and working tree were not touched. Architecture A remains normative. Architecture B remains recommended and unapproved; nothing here adopts it. No normative contract text of `aix-pe` is amended by this reply, no mechanism is implemented, no encoding, generation width, comparator or telemetry mechanism is frozen. The `aix-arch` owner remains responsible for the numerical ADR and the normative metadata-producer contract. A later version of this reply supersedes it only by a new document.

## 1. What was received

| | |
|---|---|
| document | `aix-arch` `docs/70-pe2-evidence-handoff-supplement.md` |
| revision | branch `arch/pe2-product-accumulation-adr`, commit `d6361702ab1766390dd0b243578808e42f2d5e1a`, blob `95584ecbd167cabb30f0a52f784399440c8d3a67` |
| how | read with `git show` from the local clone; read-only |
| applied to | `aix-pe` `docs/101_pe2_inherited_obligations.md`, new section 10: all 15 AE obligations, all 11 conflicts, the proposed resolutions, the two profile sets |

## 2. Stage 2 feasibility is not Architecture B correctness

Stage 2 was released to answer one question: what does a 56-bit accumulator change and cost in the EXISTING engine with its existing single-job semantics. Its disposition (owner, docs/149): DIFFERENTIAL BASELINE ACCEPTED; STRUCTURAL FEASIBILITY CONDITIONALLY ACCEPTED; FORMAL AND PHYSICAL OBLIGATIONS OPEN; not a PASS. W = 56, S = 24 is a candidate; W = 48 is the production default. No continuation across K-blocks, no reference metadata, no launch check, no invalidation path and no partition-local flush exists in RTL. Every obligation of kind C in docs/70 is therefore untouched by Stage 2, and none of kind F is closed by the stage disposition.

## 3. Reconciliation of the provisional observations in docs/70 with the FINAL COMMITTED Stage 2 evidence

docs/70 cited uncommitted work, each time marked PROVISIONAL. The committed state is `aix-pe` `7bacf27` (results docs/146, submission docs/148), followed by the follow-up of docs/149 (audit docs/150, converter domain docs/151, corrected cone check docs/153).

| obligation | docs/70, provisional | final committed evidence | difference | standing |
|---|---|---|---|---|
| **AE-4** single-job compatibility | T2-A 44 of 44 and T2-B 8 of 8 PASS; `miter_bmc_d12` not finished | T2-A 44 of 44, T2-B 8 of 8: bench PASS and counters, expected-result file, event file and per-cycle file identical to the W = 48 records (docs/146 section 1). **`miter_bmc_d12` TIMEOUT (3,600 s); `miter_cover_d12` TIMEOUT (900 s); `miter_rst_bmc_d10` TIMEOUT (3,600 s)**; canary found; none rerun. `control_cone` NOT ESTABLISHED as recorded (two defects of the checking tool); a corrected, separately preregistered check on the saved artifacts is ESTABLISHED within its structural scope (docs/153): no accumulator state in the fan-in of any control output and the same control state at both widths, at 4 x 4, 8 x 8 and 16 x 16 | the simulation observation is confirmed unchanged; the miter did not finish: whole-engine formal equivalence is NOT ESTABLISHED | **OPEN.** Accepted by the owner as the differential (simulation) baseline; not closed. Formal closure plan docs/152 part D, not authorized |
| **AE-5** overflow invariant | `bound56_base` ESTABLISHED; `bound56_induction` (k = 1) NOT ESTABLISHED; contingency k = 2 ESTABLISHED | the same three results, committed (docs/146 section 2). Audit (docs/150): the k = 2 induction step and the bounded base case use the byte-identical model; in this flow k = 2 is the plain one-step induction because clocked properties are sampled one cycle late; assumptions `a_reset` (reset in the first cycle only) and `a_terms` (at most 32,768 terms between two `first`); covers reached, canary found | none in the results. New: the audit and a PROPOSED acceptance-method amendment (AM-1), not accepted | **OPEN.** A one-cell capacity statement; whether the k = 2 proof is accepted is the owner's decision. The product-level statement needs `ksum` (stage 4) |
| **AE-6** physical feasibility | cell +8 flip-flops; accumulator-to-accumulator depth 103 to 117 (+13.6 %, T-1 fires); converter cells +11.2 % ("T-2 fires on the diagnostic pair"); 8 x 8 engine +1.6 %; 16 x 16 and 64 x 64 not complete | cell +8 flip-flops, +4.0 % cells; 8 x 8: +512 flip-flops, +1.6 % cells; 16 x 16: +2,048, +2.0 %; 64 x 64: +32,768 = 8 x 4,096 exactly, about +4 % cells (APPROXIMATE: the tool prints the NAND count to three figures at that size). Accumulator-to-accumulator depth +13.6 % (cell), +12.4 % (8 x 8), +13.5 % (16 x 16): **T-1 FIRED**. The longest path ending in an accumulator +7.3 to +8.6 %. Critical-path class unchanged (T-4 no). One 64 x 64 run failed in the tool (cause not established) and was repeated once under the preregistered contingency; both records kept | (1) **T-2 correction:** in the Stage 2 preregistration T-2 is defined on whole engines and does NOT fire; the converter's +11.2 % is a diagnostic pair reported beside it, not a trigger. (2) 16 x 16 and 64 x 64 are complete. (3) New: the cause of the depth increase is identified from the saved netlists as a ripple carry chain produced by area-driven generic mapping, two cells per bit (docs/154 section 1) | **OPEN; T-1 OPEN.** Frequency, area and the physical targets NOT EVALUATED. A proxy-technology timing study is proposed (docs/154), not authorized, and could not establish N4P feasibility. Gate G-3 unchanged |

## 4. The other obligations (all OPEN; detail in docs/101 section 10.1)

| id | reply |
|---|---|
| AE-1 | accepted as assigned: Stage 5, separate obligation, separately reviewed plan and budget. `conv_equiv` is DIFFERENTIAL and covers sign-extended 48-bit values only (2^48 of the 2^56 inputs of the 56-bit converter); the exact domain is docs/151. It does not discharge AE-1 in any part. A remark for the plan, not a result: the differential proof over 2^62 points closed in 17 s, so a combinational proof against an independent specification is likely tractable in the same flow |
| AE-2, AE-3, AE-12, AE-13 | accepted, NOT STARTED, at the stages named (3, 4, 6, 7, 9; not authorized) |
| AE-7, AE-8 | the preregistration of the real-tensor phase was amended BEFORE its first numerical execution (docs/156, commit `818ad72`): binary32 comparison; BF16 comparison against the exact value rounded ONCE to BF16; the double-rounding floor reported separately; result position against the reference scale; same dot products, same 96 configurations, no budget change. Results or blockers: docs/157 |
| AE-9, AE-10 | acknowledged as UNSUPPORTED COVERAGE. R1 covers K = 4,096 and 12,288 on one model family, sequences of at most 512 tokens, weight-times-activation products only. K near 30,000 and long-context attention products are not covered and not planned; KPRODUCT_MAX = 32,768 rests on synthetic evidence above K = 12,288 |
| AE-11 | R1 applies one bit of uniform slack to exact references; the slack of an actual constructed bound is not measured |
| AE-14 | NOT DONE. R1 uses `model/pe2/numerics_p41.py` pe2-n1.0, which predates `numerics_ref` 2.0. Until the bit-for-bit comparison is authorized and recorded, R1 results are results of pe2-n1.0 against an independent exact oracle, and are not to be cited as results of reference 2.0 |
| AE-15 | recorded as NOT OBSERVED: no -0 result word in the 52 Stage 2 runs; +0 words in five workloads; whether any is an underflowed non-zero sum was not determined. By reading only: exact zero accumulator -> +0; non-zero negative accumulator rounding to zero -> -0 |

## 5. Contract conflicts: all eleven preserved; proposed future resolutions recorded, none applied

| # | reply |
|---|---|
| CF-1 | accepted as a PROPOSED future resolution (PR-1): reference slack is a quality target, not a default abort threshold. docs/128's `slack_max` and REFERENCE_SLACK are placeholders and stay as written until the contract amendment; whether they remain at all waits for V-8 |
| CF-2 | PR-2, PR-3: missing references may be refused at command acceptance; a violation detected after acceptance needs a defined invalid-product outcome. A mapping between "refusal" (`aix-pe`) and "invalid product" (`aix-arch`) is owed in the amendment |
| CF-3 | PR-4: an out-of-range reference and an excessive K each need an explicit semantic outcome. The gap is in docs/125 4.4; encodings are not fixed |
| CF-4 | PR-5: row slack and column slack distinguishable in the diagnostic evidence; mechanism not fixed |
| CF-5 | PR-6, and integration obligation IO-G (docs/101 section 10.3): generation reuse must not permit stale-reference aliasing; a four-bit generation's equality is not identity; proof or enforceable lifetime mechanism before Stage 7 integration. `L1OWNGW` = 4 and `L1OWNR` = 8 remain working values; no width is selected |
| CF-6 | met for the preregistration (docs/156); the model-version part is AE-14, open |
| CF-7 | PR-7, PR-8, and integration obligation IO-S: consistent metadata for the same identity and generation across partitions sharing a B operand; issuer-side enforcement only with an explicit, verified issuer guarantee |
| CF-8, CF-9 | preserved as open architecture questions; no resolution proposed from this side |
| CF-10 | preserved. **512 KiB is the implementation-correlated L1 configuration** (what every PE cycle result was produced with; a working candidate, not frozen); **1 MiB is the architecture target** (D4). They are reported separately; neither replaces the other; no L1 RTL or capacity change |
| CF-11 | preserved, with the interface-specific definitions of docs/70 section 6.1: L1-to-L0 DMA-IN, system-side L1 endpoint capacity, router injection and ejection, mesh link bandwidth, L0-to-engine feeder are five distinct quantities. 256 B per cycle is the PE-correlated width of the local interfaces; it is not a sustainable network delivery rate; the 163 / 191 cycles per K-block are not applied unchanged at 32, 64 or 128 B per cycle |

## 6. Questions and notes back to `aix-arch`

1. **T-1 and the break-even figure.** docs/70 quotes an analytical break-even of about 14 % clock. The +13.6 % measured here is a GENERIC depth of a ripple chain and is not a clock figure; the two must not be compared. A proxy-technology study is proposed (docs/154) and not authorized.
2. **AE-1 specification.** For the Stage 5 plan, `aix-pe` will need the exact text of the reference rounding (`convert_b` of `numerics_ref` 2.0) at a pinned revision, and the legal reference range and accumulator range it applies to.
3. **AE-14 authorization** is a prerequisite for citing R1 against reference 2.0.
4. **Zero sign (AE-15, CF-9).** The existing converter gives +0 for an exactly zero accumulator and would give -0 for a negative non-zero accumulator that rounds to zero; the intended sign for a product is a contract question.
5. Nothing in this reply changes Architecture A's normative status or approves Architecture B.
