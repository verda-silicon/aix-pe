**Outcome in one paragraph.** Both budgets were kept (84 of 96 RTL runs, contingency unused; 266 of 512 model configurations). **Baseline:** 16 of 16
recorded runs reproduced cycle for cycle on the read-only snapshot. **First runs of the PE-1.5 candidate below 64 x 64:** 68 new runs at 8 x 8, 16 x 16,
32 x 32 and 64 x 64, every one passing its L0 and L1 content checks. **Cycle model:** the reference mode of `pe2-m0` (Model V2 plus one start-up
constant calibrated on development data) meets both thresholds on the INDEPENDENT holdout at every scale that has holdout runs: 8 x 8, 16 x 16, 64 x 64;
32 x 32 has development runs only and is not validated. **Analytical model:** its lower bounds hold on all 80 records; compute binds most runs, latency
hiding the runs with external latency, external bandwidth one gated run. **DSE (model-only):** two operand contexts are necessary and sufficient on every
workload tried; a lookahead tile-sequencing policy changes nothing on these workloads; in-flight operations and credits must grow with the external latency
as the bandwidth-delay analysis says; of the K-block mechanisms the engine-resident accumulator is fastest and the accumulator-precision spill slowest.
**Unfavourable or limited:** the gated external interface is the model's weakest class (up to 8.4 % on holdout, with a wrong split of the stall causes on
some runs); every statement about a sequencer policy, a context count other than two or K-block accumulation is MODEL-ONLY; reduced-scale results are
not evidence for 64 x 64 and are not used as such; no formal or synthesis result exists for anything here.
