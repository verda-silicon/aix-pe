## 7. Coverage, and what is not supported

| | |
|---|---|
| K actually covered | 4,096 (12 sites) and 12,288 (4 sites): 32 and 96 K-blocks of 128 |
| **NOT covered: long K** | anything above 12,288, in particular K near 30,000 (70B-class MLP projections). KPRODUCT_MAX = 32,768 rests on synthetic evidence above K = 12,288; this evaluation shows synthetic operands understate real truncation, which makes that gap more, not less, important (AE-9, OPEN) |
| **NOT covered: long-context attention** | attention score and value products (activation x activation) and any context above 183 tokens (the limit was 512; the sequences are shorter). No softmax-bound slack was measured (AE-10, AE-11, OPEN) |
| not covered | the embedding and output head; `k_proj`, `v_proj`, `gate_proj`; layers other than 0, 11, 23, 35; any second model family; batch effects; other input text |
| slack | one bit of UNIFORM slack on exact references; not the slack of an actual constructed bound |
| model of the variants | `model/pe2/numerics_p41.py` pe2-n1.0 (software; no RTL of B exists). Its agreement with `aix-arch` `numerics_ref` 2.0 is NOT established (AE-14): these are results of pe2-n1.0 and are not to be cited as results of reference 2.0 |
| activations | captured from a bfloat16 forward pass on the local Metal device; another device or library version may round intermediate values differently and capture slightly different vectors. The capture file's sha256 is recorded |
| what kind of result | tensor-level numerical accuracy of sampled dot products. **No model-level accuracy, perplexity or task-quality statement follows**, in either direction |
| W = 64 / S = 32 | evaluated in software as the preregistered reserve. This authorizes no W = 64 RTL, and Stage 2's structural evidence is about W = 56 only |

Records: `results/pe2_rt/sites/*.json` (per site, with the sha256 of the per-dot-product result patterns kept in `build/pe2_rt/results_*.npz`), `capture.json`, `download.json`, `resources.json`, `summary.json`.
