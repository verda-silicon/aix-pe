## Summary

**R1 was run once, inside every limit, after the storage cleanup. Prerequisites met: storage (64 GiB free), pinned revision, Apache-2.0 licence, local toolchain and compute.** 249,856 dot products of real Qwen3-8B weights against real captured activations, K = 4,096 and 12,288, six variants at each of 16 sites (96 configurations), against an independent exact reference. Totals over all sites:

| variant | equal to the exact value rounded once to binary32 | more than 1 ulp away | largest error (ulp) | converted to BF16, equal to the exact value rounded once to BF16 |
|---|---|---|---|---|
| 1 A (normative: blocks of 128, W = 48 / S = 24 per block, binary32 combination) | 61,705 of 249,856 (24.7 %) | 137,202 | 149,208 | 249,838 (18 differ) |
| 2 B at W = 56 / S = 24, exact references | 249,796 (60 differ, at 4 sites) | 11 (one site) | 8.75 | 249,855 (1 differs: the double-rounding floor) |
| 3 B at W = 56 / S = 24, one bit of slack per reference | 249,499 (357 differ) | 59 | 553 | 249,855 |
| 4 B at W = 64 / S = 32, exact references | 249,856 (all) | 0 | 0.5 | 249,855 |
| 5 B at W = 64 / S = 32, one bit of slack | 249,855 (1 differs) | 0 | 0.5 | 249,855 |
| 6 synthetic control (Gaussian vectors), B at W = 56 / S = 24 | 249,855 (1 differs) | 0 | 1.0 | - |

What the numbers say, per the preregistered questions (section 4): **Q-a holds at all 16 sites** (B at 56 / 24 is at least as good as A on both measures, in binary32 and in BF16). **Q-b FAILS at 4 of 16 sites** (`L0_down_proj`, `L11_up_proj`, `L23_down_proj`, `L35_down_proj`): with one bit of slack in each reference, B at 56 / 24 loses up to 553 ulp at the last layer's `down_proj`. **Q-c: the reserve W = 64 / S = 32 is indicated at those four sites** and meets both questions there. Separately, and not asked by a question: B at 56 / 24 with EXACT references is not always correctly rounded on real operands (60 results, 52 of them at `L35_down_proj`, where 11 are more than 1 ulp off). The synthetic control does not show these effects (one result off by one ulp): **Gaussian operands understate the truncation that real activations cause.** After conversion to BF16 every B variant equals the once-rounded BF16 reference except for the single double-rounding case that no binary32 result can avoid; A differs in 18 results.

These are unfavourable for the candidate W = 56 / S = 24 under reference slack and are reported as measured. They are tensor-level results of one model at K <= 12,288 with short contexts: no model-level accuracy or perplexity statement follows, K near 30,000 and long-context attention products are not covered, and the software evaluation of W = 64 / S = 32 authorizes no W = 64 RTL.
