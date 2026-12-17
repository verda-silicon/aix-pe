# 135. Real-tensor numerical evaluation: source assessment and budget PROPOSAL (nothing downloaded, nothing run)

> Status: PROPOSAL FOR REVIEW; refines docs/127 within the owner's provisional limits (docs/131 item 9). **No model was downloaded, no hosting page
> was accessed, no GPU workload and no numerical run was made.** Facts about the models below are from the implementer's knowledge of their public
> configurations and MUST BE CONFIRMED against the hosting pages when a download is approved; every such fact is marked (to confirm). The study, if
> approved, would be SOFTWARE-NUMERICAL evidence on real tensors; it would not be RTL validation.

## 1. Sources

| family | source (to confirm) | licence and access (to confirm) | what would be taken | size | kind of data |
|---|---|---|---|---|---|
| **Llama 3.1 8B** | the publisher's repository on the model hub, `meta-llama/Llama-3.1-8B` (32 layers, d = 4096, d_ff = 14336) | the publisher's community licence; GATED: an account must accept the licence terms before download. **An access decision by the owner is required; the implementer will not accept a licence on the owner's behalf** | all weights (needed to run it) | about 16 GB in 16-bit form | ACTUAL WEIGHTS; ACTUAL ACTIVATION TRACES by running it |
| **Qwen3-8B** | `Qwen/Qwen3-8B` (36 layers, d = 4096, d_ff = 12288) | Apache-2.0; not gated | all weights | about 16 GB | ACTUAL WEIGHTS; ACTUAL ACTIVATION TRACES by running it |
| **DeepSeek-V3** (not downloaded or executed as a whole) | `deepseek-ai/DeepSeek-V3`: the weights are split into many shard files; the shard index lists which tensors each holds | the publisher's model licence; not gated | ONLY the shard files that contain the selected layers: four layers' attention projections and expert / dense feed-forward matrices (d = 7168; dense d_ff = 18432 in the first layers; experts d_ff = 2048) | estimated 20 to 40 GB for four layers' shards (each shard holds several tensors; to be fixed from the index before download) | ACTUAL WEIGHTS only. **No activation trace: the model is not run.** Its A operands would be SYNTHETIC SUBSTITUTES (activations of matching width generated to the statistics measured on the two runnable models), declared as such in every result |

**What this selection does and does not cover.** Real weights of three families; real activations of two 8B-class models. **The longest real
reduction would be K = 18432 (DeepSeek-V3 dense feed-forward, with substitute activations) and K = 14336 with real activations.** The 70B-class
down-projections (K = 28672, 29568), which motivate KPRODUCT_MAX = 32768, are NOT covered by the prioritized sources: the long-K case above 18432
would remain on synthetic evidence. Covering it needs the weights of one 70B-class model (about 140 GB; activations would again be substitutes
unless a machine that runs it is provided): outside the stated priorities, noted for the owner's decision.

## 2. Requirements

| | requirement |
|---|---|
| storage | about 16 + 16 + up to 40 GB of weights; under 10 GB of captured activations and results (activations are captured only for the selected layers and sequences, in BF16). Nothing is committed to the repository except hashes, the capture script and summary statistics |
| compute for traces | forward passes of the two 8B-class models over eight input sequences each. With a GPU of at least 24 GB memory: minutes. Without one, on this machine's CPU in 16-bit or 32-bit float: feasible but slow (estimated an hour or more per model for eight sequences of a few hundred tokens: an estimate, not a measurement). **GPU availability is the owner's decision; none is assumed** |
| software | a standard inference library to run the two models and hook the inputs of the selected operators; `model/pe2/numerics_p41.py` (`pe2-n1.0`) unchanged for the comparison, its six fidelity checks re-run first |
| compute for the numerics | one million dot products of K up to 18432: minutes on this machine (the P4.1 study evaluated about 150,000 elements of K up to 32768 in minutes) |

## 3. Bounded evaluation (inside the provisional limits)

| limit (owner) | proposal |
|---|---|
| three model families | Llama 3.1 8B, Qwen3-8B, DeepSeek-V3 (weights only) |
| four layers per family | layers at 0, 1/3, 2/3 and the last of each model's depth; for DeepSeek-V3 one of the dense first layers and three expert layers |
| up to seven operator categories | attention query / key / value projection (K = d); attention output projection (K = d); feed-forward up / gate (K = d); feed-forward DOWN (K = d_ff: the long reduction); expert feed-forward down (DeepSeek-V3); the final output projection (K = d) on the two runnable models; one attention score product (query x key, both operands run-time) on the two runnable models |
| eight input sequences per runnable model | two each of: natural-language prose, source code, a long-context passage, structured / tabular text; fixed and hashed in the preregistration |
| up to 256 numerical configurations | (family x layer x operator category available) = at most 64 operand sets, each evaluated under FOUR settings = 256: A (48, 24); B (56, 24) exact references; B (56, 24) one bit of slack on the run-time operand; B (64, 32) exact |
| up to one million dot products | at most 4,096 output elements per operand set, taken as whole output rows (so that a row's reference is shared as in the engine): 64 sets x 4,096 = 262,144 elements, each under four settings = 1,048,576 evaluations; trimmed to one million by taking 3,900 elements per set |

**Metrics** (docs/127 section 5, with the owner's additions): error against the exact rational sum in ulp, relative, and normalized by the sum of
magnitudes (p50, p90, p99, maximum); correctly rounded fraction; A = B counts; the dynamic range of each element's products and the fraction of
elements whose result lies 24 or more binades below their largest product (the precondition of the adverse cancellation class), per operator
category; LAYER-OUTPUT error: the vector of an operator's outputs under each setting against the exact one, as relative L2 and maximum error per
output row; block maxima against product-wide maxima per row; metadata availability: the slack of a per-tile, a per-tensor and a by-construction
bound against the exact maxima on the captured activations, and the size and reduction cost of sidecars. Decision rule as docs/127 section 5, fixed in a
preregistration commit before any numerical run.

## 4. Budget requested (nothing is authorized)

| item | request |
|---|---|
| downloads | up to 72 GB from the three sources of section 1 (the Llama source only if the owner arranges licence acceptance) |
| GPU | optional; if none, CPU forward passes on this machine |
| numerical configurations | 256, plus 6 fidelity checks, plus a reserve of 32 for failures and reruns |
| dot products | one million |
| RTL simulation, formal, synthesis | zero |

## 5. Decisions needed before anything starts

(1) Approval to download from the three sources, and who accepts the gated licence. (2) GPU or CPU. (3) Whether DeepSeek-V3 with substitute
activations is acceptable as "representative", or a suitable MoE trace is to be provided. (4) Whether the 70B-class long-K case is to be added.
(5) Where the downloaded data may be stored.
