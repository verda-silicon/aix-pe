# 140. FINAL ARCHITECTURE HANDOFF to the `aix-arch` owner: Architecture Decision Request (product-wide accumulation) and reference-slack policy recommendation

> Status: **HANDOFF PACKAGE, prepared in `aix-pe` for the separate `aix-arch` agent and owner (PE-2 owner's direction, docs/137 items 9 and 10). NOT delivered into `aix-arch`: that repository is read-only under the `aix-pe` authorization and was not written to (read at `main` `279919eb`). Nothing is decided or applied anywhere. Architecture A remains normative; Architecture B is recommended and UNAPPROVED.** The architecture-level ADR and the normative metadata-producer contract are the `aix-arch` owner's to write; this package is their input. It is a cover document: it adds no new technical claim to docs/125 and docs/126, except the slack recommendation of section 5, which the PE-2 owner directed.

## 1. What is requested of `aix-arch`

| # | request | owner of the outcome |
|---|---|---|
| R-1 | decide whether a logical matrix product executed within one PE may use product-wide engine-resident accumulation (Architecture B) in place of the "K tiling" clause of `aix-arch` docs/42 (per-K-block window, binary32 combination of blocks = Architecture A) | `aix-arch` ADR |
| R-2 | if yes: adopt or amend the proposed semantics text (docs/125 section 1), the parameters (W = 56, S = 24, KPRODUCT_MAX = 32,768 preferred; W = 64, S = 32 reserve), the reference-exponent contract (docs/125 section 4), and update the normative reference model (`aix-arch` `model/aixv2/numerics.py` has no product-level function taking references) | `aix-arch` |
| R-3 | write the normative metadata-PRODUCER contract (who computes reference exponents, at what granularity, in what format, under what identity, available when): docs/126 part III lists what it must specify | `aix-arch` |
| R-4 | decide the reference-slack policy (section 5: recommendation) | `aix-arch` |
| R-5 | say whether any target schedule streams a tensor from its producer to its consumer along K (docs/126 part III.3: B with tight references forbids that overlap) | `aix-arch` / compiler |

Consequence of no approval: PE-2 executes long products as A; no engine change and no metadata; results stay tiling-dependent as today.

## 2. Documents and revisions (all in the private repository `aix-pe`, branch `main`)

| document | content | state |
|---|---|---|
| `docs/126_architecture_decision_handoff_numerics_and_metadata.md` | the Architecture Decision Request in its revised form: I decision requested; II consumer-side requirements CR-1 to CR-7; III what the producer contract must specify, per operand class, with the producer - consumer overlap analysis; IV subjects of the review and the normative-against-diagnostic table | the primary handoff document |
| `docs/125_pe2_conditional_numerical_architecture.md` | semantics per output element; known numerical limits; accumulator parameters; static analysis of the widening; the reference-exponent contract; validation and invalidation (NUM-V); what is not claimed | conditional design assumption in PE-2 |
| `docs/113`, `docs/116` | derivations (invariance, overflow and truncation bounds); earlier revisions of the request | history |
| `docs/120_pe2_p41_study_a_numerics.md`, `results/pe2_p41/`, `model/pe2/numerics_p41.py` (pe2-n1.0) | the preregistered software numerical study (457 of 512 budgeted runs) | SYNTHETIC data only |
| `docs/121`, `model/pe2/long_p41.py` (pe2-m1.0) | model-only studies of long products and reference delivery | MODEL only |
| `docs/133`, `docs/136`, `docs/137` | Stage 1: baseline of the existing engine; disposition | simulation baseline accepted; formal obligation open |
| `docs/139`, `tools/pe2_s2.py`, `results/pe2_s2/plan.json` | Stage 2 preregistration (W = 48 against 56 at S = 24) | NOT RUN (Docker prerequisite not met, docs/138, docs/142) |
| `docs/141`, `results/pe2_rt/inputs.json` | real-tensor evaluation, first phase (Qwen3-8B, revision `b968826d9c46`), preregistered | NOT RUN (storage blocker) |

Source revisions: `aix-pe` at the commit that contains this document (parent `d00d692`); PE-1.5 pin `pe1_5-conditional-closure` = `be36f63`; `aix-arch` `main` = `279919eb` (requirement source; unmodified). The engine all results refer to is `rtl/matrix/mx_stream.v`, `mx_cell.v`, `win2f32.v` at the pin.

## 3. Numerical results available (every one with its evidence class)

| statement | number | evidence class |
|---|---|---|
| B with one K-block equals A (the pinned reference model) on single jobs | 0 mismatches in 48,000 dot products | software model against the imported reference model; synthetic operands |
| B's result does not depend on how K is partitioned into blocks | 0 mismatches in 16,608 | software model; synthetic |
| fraction of results that are the correctly rounded binary32 | B 99.2 to 100 % on the synthetic stand-ins; A 9 to 44 % on the same data | software model; SYNTHETIC distributions, not LLM tensors |
| an adverse class exists | B is WORSE than A when large terms cancel exactly inside one K-block and the result lies 30 or more binades below (zero result at 44 binades) | software model; constructed data. Whether real tensors contain this class is unknown |
| effect of reference slack | none measured on the synthetic stand-ins up to 4 bits; about a factor two of error per bit on wide-range and cancelling data | software model; synthetic |
| cycles per K-block | 163 (B) against 191 (A) | cycle MODEL only; no RTL of B exists |
| a K = 32,768 product | 42,300 against 49,598 cycles; the bottleneck is operand loading, not accumulation | cycle model only |
| obtaining references by a pre-scan of the operands in the PE | +77 % cycles | cycle model only: the reason the references must come from the producer |
| the existing engine at W = 48 (Architecture A's block computation) | 44 of 44 runs bit-identical to the reference model at 8 x 8 to 64 x 64 | RTL simulation of the pinned engine (Stage 1) |
| real LLM tensors | NONE | the evaluation is preregistered and blocked (docs/141) |
| the widened accumulator (W = 56) in RTL | NONE | Stage 2 is preregistered and not run (docs/142) |

## 4. Metadata requirements, unresolved producer dependencies, physical-feasibility questions

**Consumer requirements (PE side, proposed): docs/126 part II, CR-1 to CR-7.** In one line each: one 8-bit reference per output row and per output column of the product (m + n bytes); valid (never below the true maximum); within the slack target of its operand class; available before the first K-block is launched; bound to tensor identity, version and ranges; immutable for the product; the PE validates per block, reports the largest slack, never completes an invalid product successfully, never retries.

**Unresolved producer dependencies (nothing upstream exists: gap AD-6).** (1) No producer, format or transport of reference exponents is specified anywhere. (2) For run-time tensors an exact or one-bit reference exists only after the last tile along K has been converted to BF16: the producer - consumer overlap along K is LOST unless the bound is known by construction. (3) Who reduces per-tile maxima to per-product references. (4) Identity and versioning of a reference set against the tensor it bounds. (5) System-wide handling of a producer fault: the PE can only invalidate. (6) The normative reference model and an ISA-level expression of "continue a product". B cannot execute a multi-block product until (1) to (4) are contracts.

**Physical-feasibility questions (all open).** (a) Cost of 8 more accumulator bits per cell in the compute array: static count only (docs/125 section 3: +8 flip-flops of about 100 per cell; a 56-position instead of a 48-position feedback adder). (b) Whether the accumulator feedback path is, or becomes, the engine's critical path. (c) Converter and read-out path growth. (d) Technology-mapped frequency and area: this repository has only a generic synthesis flow (NAND2 levels, generic cells); the PE-2 owner's physical targets (frequency degradation at most 5 % preferred, 10 % reassessment; area at most 10 %) are NOT EVALUATED and cannot be evaluated here. (e) Full-scale subsystem path attribution (AC-76) is open independently. Stage 2 would give structural evidence for (a) to (c) only; it has not run.

**Compiler and system-level implications (listed, not analysed here).** Tiling freedom along K (B removes the numerical effect of the tiling inside one PE; products split ACROSS PEs still combine in binary32); emission and placement of references with static weights; declaration of constructed bounds for run-time tensors; fault handling and retry above the PE; scheduling that must materialize an operand before its consumer.

## 5. Reference-slack policy: RECOMMENDATION for `aix-arch` approval (PE-2 owner, docs/137 item 10)

**Recommended: separate MANDATORY reference VALIDITY from producer-side numerical QUALITY targets.**

| | mandatory validity (hardware-enforced in the PE) | quality target (producer-side) |
|---|---|---|
| what | a reference is a well-formed value in its legal range (BF16 effective biased exponent, 1 to 254), bound by identity to the tensor, version and ranges of the operands actually delivered, and NOT BELOW the true maximum of what it bounds | how far above the true maximum a reference may lie: static weights exact; run-time tensors at most ONE bit |
| violation | an underestimated reference, an invalid format or range, a metadata identity mismatch | slack above the target |
| effect in the PE | the product does NOT complete successfully: it is invalidated, its destination is not sealed, no result of it is ever visible as committed before every applicable check has completed (docs/125 NUM-V), the completion says why; no retry in the PE | the product completes; the completion REPORTS the largest slack observed, explicitly; excess slack is not an automatic abort |
| who answers for it | the PE enforces; the issuer handles the invalidation | the producer (compiler, converting stage) meets the target; the system observes the reports |

Recommended reading of the one-bit run-time limit: a producer-side quality target, NOT an automatic product-abort threshold, provided every mandatory validity requirement holds. Reasons, from the material above: the slack of a product is known only when its last block is loaded, so an abort threshold discards whole products late; one bit of slack is a quality statement, not an availability mechanism; the measured cost of slack on the available (synthetic) data is small for ordinary data and grows by about a factor two per bit only on wide-range, cancelling data.

**This does not permit arbitrary references or unbounded error.** A reference above the legal range is invalid (mandatory). The contract `aix-arch` approves should state the error bound as a function of the reported slack (the truncation floor rises by one binade per bit), fix a hard upper limit of slack beyond which a reference is treated as invalid rather than merely poor, and require the reported slack to be part of the record of a result, because results of different slack are not bit-identical.

**Status in `aix-pe`.** Recommendation only. No normative contract text is amended in `aix-pe`; docs/125 section 4 and the command field `slack_max` remain the conditional placeholders they were; no diagnostic or production mode is introduced. The alternative (a normative limit whose violation prevents compliant completion) remains in docs/126 part IV for the architecture review to weigh.

## 6. What `aix-pe` will and will not do while the decision is pending

Will: keep A normative; keep Stage 3 and later (references, persistent lifecycle, multi-K-block numerics) unstarted; supply Stage 2 structural evidence and the real-tensor results to this package if and when their blockers are resolved and the owner releases them. Will not: apply any of the proposed architecture text, edit `aix-arch`, implement B semantics, or treat this package as approval.
