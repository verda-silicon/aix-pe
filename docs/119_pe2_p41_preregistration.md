# 119. PE-2 P4.1: preregistration of Study A (numerical), Study B (long products), Study C (head-of-line blocking)

> Status: PREREGISTRATION, committed BEFORE any study run. The matrices are the files `results/pe2_p41/num_plan.json` and `cyc_plan.json`, written by the
> `list` commands of the tools and committed with this document. Development work done before this commit is declared in section 5 and COUNTED.
> Evidence classes: **SOFTWARE-NUMERICAL** (Study A), **MODEL-ONLY** (Studies B, C), ANALYTICAL (closed forms). No RTL simulation, formal or synthesis
> run is made. Nothing in these studies is RTL validation of the proposed mechanism.

## 1. Budgets (independent of every earlier budget; owner, docs/118 item 12)

| study | limit | preregistered | reserve for failed runs and reruns |
|---|---|---|---|
| A numerical configurations | 512 | 444 study configurations + 6 fidelity checks + 4 development calls already made = 454 | 58 |
| B long-product cycle-model configurations | 96 | 73 + 2 development runs already made = 75 | 21 |
| C head-of-line cycle-model configurations | 64 | 44 + 1 development run already made = 45 | 19 |
| RTL simulation, formal, synthesis | 0 | 0 | - |

A configuration is run ONCE. A rerun (after a failure or a defect of a tool) is a new ledger line and counts. There is no search inside a
configuration: no parameter is tuned, no seed is chosen after seeing results, sample counts are fixed below. Ledgers: `ledger_num.jsonl`,
`ledger_num_dev.jsonl`, `ledger_cyc.jsonl` (written before each run).

## 2. Study A: software numerical accuracy

**Models** (`model/pe2/numerics_p41.py`, version `pe2-n1.0`, new; `model/reference/` imported unchanged):
A = per K-block a (48, 24) window on the block's own maxima, one rounding per block, binary32 addition in block order from +0 (aix-arch docs/42);
B = one (W, S) window per product on reference exponents, block by block with a carried accumulator, one rounding (docs/113, conditional);
EXACT = the exact sum of the products in unbounded integer arithmetic and its correctly rounded binary32: the independent reference.

**Step 0, fidelity (a precondition; `run` refuses to start unless all pass).**

| check | what | passes when |
|---|---|---|
| F1 | A, one block, K = 1, 7, 64, 128, with and without special operands, against `model/reference` `fixwin(48)` | 0 mismatches |
| F2 | A, several blocks (K = 256, 1000, 1024), against `model/reference` `tiled(fixwin, 128)` | 0 |
| F3 | the exact reference against `model/reference` `exact` | 0 |
| F4 | a scalar transcription of `mx_cell.v` and `win2f32.v` (written from the RTL text: saturating deficits, 40-bit magnitude, wrapping W-bit accumulator, guard and sticky) at W = 48 and W = 56, single jobs, against `fixwin(48)` | 0 |
| F5 | B (56, 24), exact references, K = 1024, 4096, against `model/reference` `fixwin(W = 56, kmax = 32768)` (whose S is 24) and against the transcription at W = 56 with product references | 0 |
| F6 | the rounding function against `model/reference` `round_f32`, 20,000 random cases | 0 |

What fidelity does and does not give: `model/reference/numerics.py` is the imported aix-arch model that the engine RTL was checked against bit for bit
upstream and that the content checks of the recorded RTL runs use. A match with it makes architecture A's SINGLE-BLOCK arithmetic
COMPONENT-CORRELATED with the existing engine. **B has no RTL; a match with a transcription of the existing cell at a width the RTL was never built
with is software agreement, not RTL evidence.**

**Operands: all SYNTHETIC. No real workload trace exists in the repositories; none is used, and no result of this study is a statement about a real model's tensors.**
Seed 20261216 (fidelity 20261217; development 77). Operands are a function of (seed, distribution, K) only: A and B see identical operands.

| distribution | construction | role |
|---|---|---|
| `gauss` | a ~ N(0, 1), b ~ N(0, 0.02) | stand-in for activations x weights |
| `relu` | a = max(N(0, 1), 0), b as above | half the activations exactly zero |
| `heavy` | a ~ Student t (3 d.o.f.); b ~ N(0, 0.02) with 0.1 % of the entries x 50 | heavy tails and outliers |
| `wide` | both operands +-[1, 2) x 2^U{-20..20} | wide exponent range |
| `blockscale` | a x 2^U{-12..12}, b x 2^U{-6..6}, one scale per 128-element block | loud and quiet K-blocks |
| `cancel` | gaussian; the last term cancels the rest to about 2^-8 of its size | severe cancellation |
| `sbin30`, `sbin44` | small terms; exactly cancelling pairs 30 / 44 binades larger, partners adjacent (same block), in every block | small terms with large cancelling terms, inside blocks |
| `sbx30`, `sbx44` | the same, partners 128 apart (different blocks) | cancellation ACROSS blocks |
| `quiet30`, `quiet44` | the large cancelling pairs all in block 0; every other block small only | the case predicted to favour A (docs/116 section 4) |
| `zero` | every term has an exactly cancelling partner in another block | exact zero results |
| `sp_*` | NaN; infinity; infinity x 0; +infinity and -infinity; products of 2^200 that cancel exactly across blocks; a sum that overflows binary32; products near 2^-150; a row reference one too low | special values, overflow, underflow, underestimation |

**Sample counts (output elements per configuration, fixed):** 1000 for K <= 1024; 256 for K = 4096, 8192; 128 for K >= 16384.

**Matrix (444 configurations; `num_plan.json`).** N1: 12 distributions x K in {1024, 4096, 8192, 16384, 29568, 32768} x {A; B (56, 24) exact} = 144.
N2 partitions: 4 distributions x K in {1024, 8192, 32768} x {A blocks of 64; A uneven blocks; B blocks of 64; B uneven; B reversed order} = 60.
N3 references: 6 distributions x K in {4096, 32768} x {row reference too high by 1, 2, 4, 8 bits; one bound for the whole tensor} = 60.
N4 width and fraction bits: 4 distributions x K in {4096 .. 32768} x {W = 48 with S = 31 - log2 K; W = 64 with S = 47 - log2 K} + static (48, 16) at K = 4096 and 128 = 40.
N5 single job: 12 distributions x K in {1, 16, 64, 128} x {A, B} = 96. N6 zero results: 7 lengths x {A, B} = 14. N7: 8 scenarios x K in {1024, 32768} = 30.

**Metrics per configuration.** Error = |result - exact sum| as an exact rational: in ulp of the correctly rounded result (p50, p90, p99, max, mean), relative
to |exact| (p50, p99, max), and relative to the sum of the magnitudes of the products (p99, max: the absolute-error measure that does not blow up under
cancellation). Counts: correctly rounded results; exact-zero results expected and mismatched; zero results where the exact sum is not zero; special
results expected and mismatched; unexpected non-finite results; window overflow (B); elements with an operand above its reference (B). Across
configurations on the same operands: A = B bit for bit; B across partitions bit for bit.

**Hypotheses (derived in docs/113, docs/116; stated before the runs).**

| id | hypothesis |
|---|---|
| HA-1 | all six fidelity checks pass |
| HA-2 | single jobs (N5): B (56, 24) with the block's maxima equals A bit for bit on every element |
| HA-3 | B is identical bit for bit across block sizes, uneven partitions and reversed order (N2); A is not |
| HA-4 | on `gauss`, `relu`, `heavy`: B is correctly rounded on at least 99 % of the elements with a maximum of at most 1 ulp at every K; A's correctly rounded fraction falls and its tail grows with the number of blocks |
| HA-5 | `sbx*`: A's error exceeds B's by orders of magnitude. `quiet44`: B loses the result (zero or grossly wrong) where A is accurate. `quiet30`, `sbin*`: no large difference |
| HA-6 | a reference t bits too high costs at most a factor 2^t in the truncation error; on the realistic stand-ins the maximum stays at or below 1 ulp for t <= 4; a tensor-wide bound is worse than a per-row bound where rows differ in scale (`blockscale`, `wide`) |
| HA-7 | W = 48 with the growth-bound S is measurably worse than (56, 24) on `wide` and `blockscale` and changes single-job results at static S = 16; (64, larger S) changes nothing measurable on the realistic stand-ins |
| HA-8 | exact zeros: both give +0 on every element |
| HA-9 | special values: identical outcomes, except products that overflow binary32 and cancel across blocks, where A gives NaN and B the finite exact result; an underestimated reference is detected on every affected element |

**Decision methodology (fixed now).** A recommendation for B as the research direction to carry to the architecture decision requires ALL of: (a) HA-1;
(b) HA-2 with zero mismatches; (c) HA-3 with zero mismatches; (d) on each of the three realistic stand-ins and at every K, B's p99 AND maximum error
in ulp at or below A's; (e) no window overflow anywhere. If (d) fails on any stand-in, B is not recommended on accuracy grounds. Independently, every
distribution on which B is WORSE than A by more than 1 ulp at the maximum is listed with its magnitude, and the recommendation must state whether that
class can occur in the target workloads and what protects against it. **Neither the average error nor the theoretical bound decides alone:** the bound
is reported next to the measured maximum, and the adverse classes are reported whatever the averages say. Reference requirement: exact references are
declared NECESSARY only if a bound of t <= 2 bits makes criterion (d) fail on a realistic stand-in; otherwise a conservative bound of the largest t
that keeps (d) is declared admissible numerically, with its cost in reproducibility stated. W / S: (56, 24) is kept unless N4 shows a realistic
stand-in on which another setting changes the outcome of (d).

## 3. Study B: long products in the cycle model

**Model.** `model/pe2/long_p41.py`, version `pe2-m1.0` (new), over `model/pe2/cycle.py` `pe2-m0.2` and Model V2, both imported UNCHANGED. One product
of 64 x K x 64 in K / 128 blocks, FULL mode, engine-resident accumulation (the model's "resident" mode) or conversion per block combined in the PE
("b32", architecture A's mechanism); only the final result exported. Additions and their assumptions: section header of the file. **Every result is
MODEL-ONLY**; the reference mode's RTL correlation (docs/107) does not extend to resident accumulation, a sequencer, wider links or metadata.
Limitations carried over: the L0's own arbitration is not simulated; the gated-interface class is the model's weakest; 64 x 64 only.

**Matrix (73 configurations; `cyc_plan.json`; default profile 4 in flight / 8 credits).** B1 product length: K in {4096, 8192, 16384, 29568, 32768} x
{resident, b32} x latency {0, 128} = 20. B2 link capacity: K in {4096, 29568, 32768} x {5, 6, 8 words per cycle: 1.25x, 1.5x, 2x, applied to the external
link, DMA-IN / DMA-OUT and the L1 lanes together} x latency {0, 128} = 18, and b32 at K = 32768 x 3 widths = 3. B3 metadata: K in {4096, 32768} x
{references delivered; per-block sidecar reduced in the PE; operand pre-scan} x latency {0, 128} = 12. B4 latency and profiles: K = 32768 x {2 / 4,
4 / 8, 8 / 16} x latency {0, 128, 512}, and five points at K = 4096 = 12 new. B5 L1 and service: K = 32768 x {single-port banks; read latency 4; both;
external link gated 128 of 256 cycles} x latency {0, 128} = 8.

**Metrics.** Total cycles; cycles per K-block; first injection (start-up latency); accumulator occupancy (first injection to the product's completion);
matrix utilisation; the largest wait class and all wait classes; operand and external traffic; L1 occupancy maximum; the metadata delay applied.
Metadata GENERATION upstream (availability of references for dynamic tensors) cannot be modelled inside one PE and is treated analytically.

**Hypotheses.**

| id | hypothesis (as derived BEFORE any run) | note |
|---|---|---|
| HB-1 | cycles per block are independent of K within 5 % from 4096 to 32768 (a long product is a steady stream) | |
| HB-2 | at the current link the operand link binds (demand / supply 1.00, docs/113) and a wider link shortens the product roughly in proportion until the array binds at 128 cycles per block | **the two development runs of section 5 already contradict this** (164.5 cycles per block at 4 AND at 8 words per cycle, largest wait class `l0_load`); it is kept as the derived expectation and tested by B2 |
| HB-3 | delivered references cost less than 1 % of a K = 32768 product; a sidecar reduction less than 2 %; a pre-scan about doubles the product's time | |
| HB-4 | latency 128 is hidden by 4 / 8; at latency 512 only 8 / 16 stays within 10 % of latency 0; 2 / 4 collapses | |
| HB-5 | resident accumulation is faster than conversion per block at every K at latency 0, by at most (n - 1) / (k + n - 1) = 33 % | |
| HB-6 | single-port banks and read latency 4 cost a long product more than they cost stream tiles (no margin) | |

**Decision methodology.** The ACTUAL BOTTLENECK of a configuration is the wait class with the most matrix-wait cycles, cross-checked by which capacity
change moves the result. The current link has SUFFICIENT EFFECTIVE MARGIN for long products if (i) at 4 words per cycle the largest wait class of B1 is
not an external or L1 class at latency 0, and (ii) doubling the link changes cycles per block by less than 5 %. Otherwise the smallest capacity of
{5, 6, 8} that brings cycles per block within 5 % of the 8-word result is reported as the sensitivity point (NOT selected: owner). Pre-scan is
declared incompatible with streaming if it adds more than 25 % to a K >= 4096 product.

## 4. Study C: head-of-line blocking

**Model.** The same `pe2-m1.0`. Work items: LONG = a 64-row product of K = 4096 (32 blocks) or 16384 (128 blocks); SHORT = one 64 x 128 x 64 job. In
SPLIT every item is two 32-row halves. Mixtures: M1 = 1 long (4096) + 16 short; M2 = 1 long (16384) + 16 short; M3 = 2 long (4096) + 32 short. All
items are present at cycle 0 (latency of an item = its completion cycle); in-order sequencing per partition, non-preemptive; the ARRANGEMENT is the policy:

| arrangement | meaning |
|---|---|
| `F_LF` | FULL; long first, then the shorts (arrival order, long ahead) |
| `F_SF` | FULL; shorts first (shortest job first at acceptance) |
| `F_ALT` | FULL; shorts served only at product boundaries: half before / between, half after |
| `S_R1` | SPLIT, ONE live product in the PE: the long halves one after the other in partition 0, all short halves in partition 1 |
| `S_R2LF` | SPLIT, a live product in EACH partition (the two halves of the long product, B shared), then the shorts on both |
| `S_R2SF` | SPLIT, the shorts first on both partitions, then the two long halves |

**Matrix (44).** C1: 3 mixtures x 6 arrangements x latency {0, 128} = 36. C2 contention: M1 x {F_LF, S_R1, S_R2LF} x {2 / 4, 8 / 16} at latency 128 = 6.
C3: M1 x {F_LF, S_R1} with conversion per block = 2. Known asymmetry, stated now: in `S_R1` the two halves of an item run one after the other and
each fetches its B operand again (the generator makes every tile's operands new), which overstates `S_R1`'s traffic against `S_R2*` (B shared).

**Metrics.** Total cycles and useful MACs per cycle (aggregate throughput); completion cycle of the shorts: first, mean, median, p95, maximum;
completion of the long products; accumulator occupancy; utilisation; wait classes; external traffic. Starvation: assessed from the arrangements
(a policy that can postpone an item without bound) analytically, not by a run.

**Hypotheses.** HC-1: `F_LF` delays every short by the whole product; `F_SF` minimises the mean short latency and delays the long product by the shorts'
total. HC-2: `S_R1` makes short latency independent of the long product's length (M1 against M2) at a cost in aggregate throughput against FULL.
HC-3: `S_R2LF` completes the long product earliest among the SPLIT arrangements and blocks the shorts as `F_LF` does. HC-4: with shared external
service, the shorts in `S_R1` lengthen the long product (cross-partition contention), more under 2 / 4 than under 8 / 16.

**Decision methodology.** Residency recommendation: independent partition residency (two live products in SPLIT) is recommended over one product per
PE only if `S_R2*` improves total cycles or long-product completion by more than 10 % on at least two mixtures WITHOUT the complexity analysis
(docs/118 item 3 list) finding a shared resource that breaks independence; otherwise one live product per PE is the recommended baseline and the
other is recorded as an option. No policy with preemption is evaluated.

## 5. Development work done before this preregistration (declared; counted in section 1)

| what | ledger | result seen |
|---|---|---|
| 4 calls of the numerical tool on the DEVELOPMENT seed 77 (gauss K = 1024 A and B; quiet44 K = 4096 B; zero K = 29568 B), to make the tool run | `ledger_num_dev.jsonl` | A: 42 % correctly rounded, B: 100 % on the gaussian case; B returns zero on `quiet44`; zeros exact. These match the derived expectations and changed no hypothesis |
| 2 runs of the cycle model: K = 4096 resident at 4 and at 8 words per cycle | `ledger_cyc.jsonl` (kind dev, study B) | 5,900 and 5,740 cycles; 164.5 cycles per block at both; largest wait class `l0_load`. Contradicts HB-2 as derived; HB-2 is kept as written and marked |
| 1 run: mixture M1, `S_R2LF` | `ledger_cyc.jsonl` (kind dev, study C) | finished; 7,881 cycles. No hypothesis changed |
| planning of two bases in the read-only snapshot (the pinned planner; no simulation) | `cyc_bases.json` | planned |

No study configuration has been run. Matrices, seeds, sample counts, metrics and decision rules above are fixed from this commit on.
