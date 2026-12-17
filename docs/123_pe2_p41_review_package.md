# 123. PE-2 P4.1 review package: numerical and streaming feasibility

> Status: SUBMISSION FOR REVIEW. **Stopped for review.** P4.1 ran three preregistered studies inside their own budgets and wrote documents. Not done and
> not authorized: P5, any RTL change, any RTL simulation, formal or synthesis run, any production-default change, any contract amendment, any change of
> `aix-arch`. Architecture A remains the normative baseline; B is not approved. PE-1.5 stays CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS
> OPEN; tag `pe1_5-conditional-closure` = `be36f63`. Gate B models and results (`model/pe2/cycle.py`, `results/pe2/`) are unchanged.
> **Evidence classes:** ANALYTICAL (closed forms), SOFTWARE-NUMERICAL (Study A; synthetic operands), COMPONENT-CORRELATED (architecture A's single-block
> arithmetic, through the reference model the engine was checked against), MODEL-ONLY (Studies B, C). **Nothing proposed for PE-2 is RTL validated.**

## 1. Contents (docs/118 item 13)

| content | where |
|---|---|
| numerical A / B comparison | docs/120 section 2 |
| recommended numerical architecture and justification | docs/121 section 1 |
| recommended W, S, KPRODUCT_MAX | docs/121 section 2 |
| exact versus conservative reference requirements | docs/121 section 3 |
| metadata-producer feasibility and cost | docs/121 section 4 |
| long-product performance results | docs/120 section 3 |
| operand-link bandwidth recommendation | docs/121 section 5 |
| FULL / SPLIT residency recommendation | docs/122 section 1 |
| head-of-line blocking results | docs/120 section 4 |
| updated Architecture Decision Request | docs/116 section 9 (revision 2) |
| remaining physical-feasibility risks | docs/122 section 5 |
| updated implementation entry gates | docs/122 section 6; register docs/101 section 7 |
| complete budget and reproducibility records | docs/120 sections 1, 5; `results/pe2_p41/` (plans, ledgers, per-configuration results and result bits); preregistration docs/119 at commit `dc7d762` |
| the owner's decision as recorded | docs/118 |

## 2. Budgets

| study | limit | used | note |
|---|---|---|---|
| A numerical | 512 | 457 | 444 configurations + 1 rerun after a failed run + 6 fidelity checks + 2 failed fidelity attempts + 4 development calls |
| B long products | 96 | 75 | 73 + 2 development runs |
| C head-of-line | 64 | 45 | 44 + 1 development run |
| RTL simulation / formal / synthesis | 0 | 0 | |

Three failed runs, each recorded before its fix and counted: a crash of the operand generator in the fidelity step; a fidelity check that generated
inputs with magnitude zero and a negative sign (a defect of the check: no non-zero value mismatched); a crash of the generator on one single-job
configuration (384 completed configurations kept; that one run again). **One deviation from the preregistration:** check F6 draws magnitudes of at
least 1. No matrix entry, seed, sample count, metric or decision rule was changed after the preregistration commit.

## 3. Findings

| # | finding | class |
|---|---|---|
| 1 | The software models represent the specified semantics: six fidelity checks, zero mismatches | software; A's single block component-correlated |
| 2 | B (56, 24) equals A on single jobs: 0 of 48,000 elements differ | software (the RTL requirement is still to be verified) |
| 3 | B is partition- and order-invariant: 0 of 16,608; A is not (60 to 96 % of ordinary elements change) | software |
| 4 | Realistic stand-ins, K = 1024 to 32768: B correctly rounded on 99.2 to 100 % (maximum 0.5001 ulp); A on 9 to 44 % (maximum 1,664 ulp) | software, synthetic |
| 5 | **B is worse than A** when large terms cancel exactly inside one block and the result is 30 or more binades smaller: median relative error 0.3 % against 2e-5 to 1.5e-4; at 44 binades B returns zero on every element. A is worse than B (loses everything) when the cancellation is across blocks | software, synthetic |
| 6 | Reference bounds: no measurable effect up to 4 bits of slack on the stand-ins; about a factor of two per bit on the adverse classes. Underestimation is detected before launch on every affected element | software, synthetic |
| 7 | W = 48 with the growth-bound S degrades wide-range data and changes single-job results; W = 64, S = 32 changes nothing on the stand-ins and helps the cancellation classes by 10^3 to 10^4 | software, synthetic |
| 8 | A long product runs at 163 cycles per K-block (B's mechanism) or 191 (A's), at every K: 42,300 against 49,598 cycles at K = 32768 | model-only |
| 9 | **The bottleneck is the L0-to-engine operand load, not the link**; a link up to twice as wide changes the product by 0.4 % or less. My P4 statement of a zero-margin link was wrong (it ignored that load) | model-only |
| 10 | References delivered cost 0.01 to 0.3 %; reduced in the PE 0.3 to 0.6 %; a pre-scan 69 to 77 % with doubled traffic | model-only |
| 11 | Latency 128 needs 4 / 8 (2 / 4 costs 22 %); latency 512 needs 8 / 16 (4 / 8 costs 79 %); L1 read latency 4 costs a long product 18 %; a half-gated link 57 % | model-only |
| 12 | Exact references of run-time tensors are available only after the whole K extent is produced: producer - consumer overlap along K is lost under B with exact references | analytical |
| 13 | FULL: the order of a non-preemptive queue moves latency between items only. SPLIT with a live product per partition: 12 to 16 % fewer total cycles than FULL. SPLIT with one live product per PE: shorts isolated, 24 to 48 % more total cycles | model-only |
| 14 | SPLIT is far more sensitive to the in-flight limit (2 / 4 at latency 128: +67 to +75 % against +15 % in FULL) | model-only |

Hypotheses refuted by the studies (kept as written in docs/119): HB-2 (the link binds); part of HA-5 (`quiet30` and `sbin30` were predicted
indifferent); part of HA-9 (B's result in the overflow-cancellation case was predicted exact); part of HB-6 (single-port banks were predicted costly).

## 4. Recommendations (each for decision; none is a selection)

1. **Numerical architecture:** carry B to the architecture decision as the recommended direction, with A normative until then; no dual modes. Reservations: finding 5; no real traces; no RTL.
2. **W = 56, S = 24, KPRODUCT_MAX = 32768** as candidates; W = 64, S = 32 in reserve.
3. **References:** valid upper bounds with a slack limit (proposal: 0 bits for static weights, 1 bit for run-time tensors); a normative reference model that takes references as input; launch check mandatory; slack reported.
4. **Metadata producers:** compiler / loader for static weights; the BF16-producing stage (epilogue, vector unit) for run-time tensors, with declared conservative bounds where producer - consumer overlap matters. A producer contract is an entry gate for B.
5. **Operand link:** keep 4 words per cycle; no wider link. If long products must be faster, study the operand load path.
6. **Residency:** one live product per partition (two in SPLIT) with per-partition references, per-partition abort flush, shared B only between the two halves of one product; one-per-PE as a configuration fallback.
7. **Concurrency:** 4 / 8 as the P5 planning starting point (decided by the owner); 8 / 16 where latency exceeds about 128 cycles.
8. **Engine:** stages E0 to E5 (docs/122 section 2); the accumulator widening is a compute-datapath stage of its own.

## 5. Decisions requested

1. docs/116 revision 2, section 9.4: is B to be pursued to approval; on what further evidence?
2. The reference rule (bounds with a slack limit against exact maxima) and the slack limit.
3. Whether a metadata-producer contract is to be drafted now (it concerns components outside PE-2) and by whom.
4. W, S, KPRODUCT_MAX as candidates; whether W = 64, S = 32 is to be studied further.
5. Residency: per partition with the stated conditions, or one per PE.
6. Whether the operand load path is to be studied (it would be the first study of a mechanism inside the engine and feeder).
7. The region-authorization boundary and AUTH-1 (docs/122 section 3); the assumptions an endpoint must keep (docs/122 section 4).
8. The entry-gate table (docs/122 section 6), in particular which gates bind the isolated engine stages.
9. Follow-ups, PROPOSED and not run: (F-A) the numerical study repeated on real tensors, if traces can be provided (none exist in the repositories; this needs material from outside PE-2); (F-B) additional seeds and larger samples for the tail at K >= 16384; (F-C) the cycle model with an arrival process for the mixtures.
10. Whether P5 planning may begin, and in which order relative to the architecture-level decision.

## 6. What this package does not establish

Anything on RTL; anything about real model tensors; area, timing or power; any safety or progress property (OB-2, OB-3, OB-8, C1 to C3 are untouched);
32 x 32 (still unvalidated in the cycle model); scales other than 64 x 64 for Studies B and C; that the operand load path behaves under a resident
product as the model's closed form says.
