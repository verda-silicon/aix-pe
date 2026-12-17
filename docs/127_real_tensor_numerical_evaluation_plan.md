# 127. Real-tensor numerical evaluation: PLAN for architecture-level review (NOT EXECUTED; not authorized)

> Status: PLAN. **Nothing in it has been run, no data has been obtained, and nothing may be until its data sources and budget are approved** (owner,
> docs/124 item 10). It would be a SOFTWARE-NUMERICAL study of the two semantics on real tensors; it would not be RTL validation. No real tensor or
> trace exists in the repositories today.

## 1. Question

Do the results of the synthetic study (docs/120 section 2) hold on tensors of the target workloads: is B at least as accurate as A where it matters,
and do the adverse classes (large exactly cancelling terms with a result 24 or more binades below, confined to few K-blocks) occur?

## 2. Tensor sources (to be approved; each needs material from OUTSIDE PE-2)

| source | what it gives | access requirement | feasibility |
|---|---|---|---|
| S1 published weights of the workloads the pinned architecture lists (`model/aixv2/workloads.py`: Llama-3.1-8B and 70B, Qwen2.5-72B, DeepSeek-V3, Qwen3-235B) | the STATIC operand (B) of projection and feed-forward products, at real scale and K (d_ff up to 29,568) | download of public checkpoints (tens to hundreds of GB each); their licences; storage; an approved decision to fetch external data | feasible for the two smallest without special hardware; the largest need storage only (no inference) if activations come from S3 |
| S2 activations captured by running a model on text | the RUN-TIME operand (A): inputs of each projection, per layer | S1 plus compute for forward passes (the 8B model on one accelerator or slowly on CPU; the 70B-class models need substantial memory); a prompt set; BF16 rounding of captured binary32 / BF16 activations | feasible for the 8B model; the large models only with resources this repository does not have |
| S3 activations from a small proxy model of the same architecture family | run-time operands at reduced width and K | modest compute | feasible; but K stays far below 32768: it does not cover long K |
| S4 an owner-provided trace set | whatever the architecture owner considers representative | to be provided | unknown |

**Declared in advance:** a study on S1 + S3 alone would cover real weights with proxy activations and would NOT be "validation on real LLM tensors"
for the long-K products; only S1 + S2 on a model with d_ff near 30,000, or S4, covers the case that motivates KPRODUCT_MAX = 32768.

## 3. Coverage

| dimension | values |
|---|---|
| products | attention projections (K = d); feed-forward up / gate (K = d); feed-forward DOWN (K = d_ff: the long reduction); output projection (K = d); where available, expert layers |
| layers | first, middle, last thirds; at least 6 layers per model |
| elements | whole output rows sampled: the reference of a row is shared by all its outputs, which the synthetic per-element study did not represent |
| inputs | at least 3 prompt categories (natural text, code, long context), fixed in the plan before capture |
| K-block partitions | blocks of 128 in natural order; one alternative order (for A's sensitivity; B must be identical) |

## 4. Comparisons (fixed)

A (48, 24; binary32 combination) against B at (56, 24) and at (64, 32); references exact and with one bit of slack on the run-time operand (static
operand exact); the exact rational sum as the reference; the software of `model/pe2/numerics_p41.py` (`pe2-n1.0`) UNCHANGED, after its fidelity checks
are re-run.

## 5. Metrics and decision methodology (to be preregistered with the approved sources)

As docs/119 section 2: error in ulp of the correctly rounded result (p50, p90, p99, max), relative, and normalized by the sum of magnitudes;
correctly rounded fraction; zero and non-finite mismatches; A = B counts. In addition, per output element: the DYNAMIC RANGE of its products (largest
magnitude against the result) and the fraction of elements whose result lies more than 24 binades below their largest product (the precondition of
the adverse class), per layer and product type; the spread between block maxima and product-wide maxima per row (what product-wide alignment costs);
the slack a per-tile or per-tensor bound would have. Decision rule, stated now: B's recommendation stands on real tensors if on every product type
its p99 and maximum error are at or below A's; the reserve (64, 32) is indicated only if (56, 24) fails that somewhere and (64, 32) does not; the
frequency of the adverse precondition is reported whatever the error statistics say.

## 6. Metadata availability and producer-side cost (measured on the same data)

Per tensor: the distribution of row and column maxima; how a bound known by construction (per-tensor maximum after normalization, declared activation
range) compares with the exact maxima, i.e. the slack such bounds would really have; the size of per-tile sidecars; the reduction work per product.

## 7. Proposed budget (for approval; nothing is spent)

| item | proposal |
|---|---|
| models | at most 2 (one 8B-class with captured activations; one 70B-class with weights, and activations only if resources are provided) |
| numerical configurations | at most 384: (product types x layers x models) x {A; B (56, 24); B (64, 32)} x {exact; one-bit slack}, with at most 256 output rows of 64 elements per configuration |
| forward passes for capture | at most 64 prompts per model |
| storage | to be stated with the chosen sources; no tensor is committed to the repository (hashes and summary statistics only) |
| RTL simulation, formal, synthesis | zero |

## 8. What it needs before it can start

Approval of the sources (and of fetching external data at all); a machine with the storage and memory; the budget; a preregistration commit as in
P4.1. Risks: licences of checkpoints; that only proxy-scale activations are obtainable, which would leave the long-K case on synthetic evidence.
