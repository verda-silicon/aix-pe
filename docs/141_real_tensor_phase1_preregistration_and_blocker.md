# 141. Real-tensor evaluation, first phase (Qwen3-8B): preregistration, and the BLOCKER that stopped it

> Status: PREREGISTRATION of the evaluation the owner authorized (docs/137 item 8), and a BLOCKER REPORT. **The evaluation is STOPPED before any download: the storage requirement cannot be met on this machine (section 2). No model file was downloaded, no GPU was used, no dot product was evaluated.** Two small public metadata requests were made to confirm the source (the model index and `config.json`); they carried no project or user information.

## 1. Source, confirmed

| | |
|---|---|
| model | `Qwen/Qwen3-8B` on the Hugging Face hub |
| revision | `b968826d9c46dd6066d109eabc6255188de91218` (last modified 2025-07-26); the evaluation pins this commit |
| licence | Apache-2.0 (the repository's `LICENSE`, 11,343 bytes); NOT gated; no terms to accept |
| size | 16.40 GB: five `safetensors` shards (3.996, 3.993, 3.960, 3.188, 1.245 GB) plus tokenizer and configuration; inside the 25 GB download limit |
| shape (from `config.json`) | 36 layers; hidden 4,096; MLP intermediate 12,288; 32 heads of 128, 8 key / value heads; stored as bfloat16 |
| local compute | Apple M2 Max, 32 GB unified memory; PyTorch 2.6.0 with the Metal backend available, transformers 4.51.3 (the model's configuration names 4.51.0). Eight forward passes of at most 512 tokens in bfloat16: minutes, far inside four GPU-hours. No paid or cloud resource |

## 2. BLOCKER: storage

| requirement | state |
|---|---|
| download volume 16.40 GB | the data volume has 16 GiB free (926 GiB, 99 % used) at the time of this record |
| working storage (model, cache, activation captures, intermediate results; owner's limit 60 GB, real need about 22 GB) | NOT AVAILABLE: the download alone would leave less than 1 GB free while Stage 2 builds and synthesis are using the same volume, and macOS places swap there |

**Disposition: STOPPED, reported.** Nothing was deleted to make room. For information only: this repository's own `build/` directory holds 59 GB of products of earlier stages (simulator objects, solver work directories); it is not version-controlled and may hold logs that earlier documents refer to, so removing any of it is the owner's decision, not taken here. About 30 GB free (or an external volume for the model cache) would unblock the phase as preregistered below.

## 3. Preregistered evaluation (unchanged by the blocker; to be run only when section 2 is resolved)

**Operands.** ACTUAL WEIGHTS: the stored bfloat16 tensors of the pinned revision, used as BF16 operands bit for bit. ACTUAL ACTIVATIONS: the input vector of the evaluated linear operator at a token position, captured from a forward pass of the unmodified model in bfloat16 on the sequences of `results/pe2_rt/inputs.json` (eight sequences written for this purpose, each with its sha256, at most 512 tokens after tokenization, truncated there if longer), used as BF16 operands bit for bit. SYNTHETIC control: the same weight rows against Gaussian vectors scaled to the captured vector's root mean square. Every result row is labelled with which of the three it is.

**Sites (16).** Layers 0, 11, 23, 35 x operators `q_proj` (K = 4,096), `o_proj` (K = 4,096), `up_proj` (K = 4,096), `down_proj` (K = 12,288). A dot product is one output element: one weight row against one activation vector.

**Samples (249,856 dot products, limit 250,000).** Per site: 8 sequences x 4 token positions (the positions at 1/5, 2/5, 3/5, 4/5 of the sequence length, rounded down) = 32 vectors; x 488 output rows (rows `floor(i x N / 488)`, i = 0 to 487, of the operator's N outputs). 16 x 32 x 488.

**Numerical configurations (96, limit 96).** Per site, on the same dot products:

| # | variant | references |
|---|---|---|
| 1 | Architecture A (normative): K-blocks of 128, window W = 48 / S = 24 per block, binary32 combination of the block results in order | per block (as the engine computes them) |
| 2 | B at W = 56 / S = 24 | exact product-wide maxima |
| 3 | B at W = 56 / S = 24 | every reference one binade above exact (one bit of slack) |
| 4 | reserve W = 64 / S = 32 | exact |
| 5 | reserve W = 64 / S = 32 | one bit of slack |
| 6 | synthetic control: B at W = 56 / S = 24, exact references, Gaussian vectors | exact |

Implementation of 1 to 5: `model/pe2/numerics_p41.py` (version pe2-n1.0, unchanged), the software model of P4.1.

**Independent reference.** Exact integer arithmetic on the BF16 operand values (each a signed integer times a power of two), summed exactly and rounded once to binary32, round to nearest even; written separately from the window model and sharing no code with it.

**Metrics per site and variant.** Fraction bit-identical to the correctly rounded binary32; error in units of the last place of the exact result (mean, 99th percentile, maximum); relative error against the exact sum; counts of results differing in sign or by more than 1 ulp; counts of overflow, invalid and special results; the distribution of the engine's own truncation (bits discarded below the window); the difference between variants 2 and 3 and between 4 and 5 (the cost of one bit of slack).

**Decision methodology (inputs to the architecture review, not acceptance).** Q-a: variant 2 is at least as good as variant 1 at every site on the fraction correctly rounded and on the maximum error. Q-b: the one-bit-slack variant 3 stays within 1 ulp of variant 2's maximum error at every site. Q-c: the reserve is indicated only where 2 fails Q-a or Q-b and 4 meets it. Each is reported per site with its numbers; a site where a criterion fails is reported as failing, and the result is not averaged over sites.

**Coverage statement to be reported.** Actual K covered: 4,096 and 12,288 (32 and 96 K-blocks of 128). Not covered: K above 12,288 (larger models' MLP projections), the embedding and output head (N = 151,936), attention score and value products (activation x activation), any second model family. No statement about model-level accuracy or perplexity follows from tensor-level results.

**Budget record.** One model family; four layers; eight sequences of at most 512 tokens; 96 configurations; 249,856 dot products; 16.40 GB download; at most 60 GB working storage; at most four GPU-hours; no cloud. Used so far: 0 of each (two metadata requests of a few kilobytes).
