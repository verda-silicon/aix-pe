## Summary

**Status: Stage 2 executed inside its budgets and SUBMITTED FOR REVIEW. Not a PASS.** Scope as released (docs/143 items 4 to 6): the existing engine with W = 48 against W = 56 at S = 24, by parameter only. Nothing under `rtl/` was written or changed; the production default is W = 48; Architecture B, continuation, metadata, flush, sequencer, L1 and system were not touched; W = 64 was not implemented or synthesized.

| question | answer | evidence class |
|---|---|---|
| does the unmodified engine elaborate and run at W = 56? (H2-2) | yes, no source edit | simulation, formal elaboration, synthesis |
| does it behave identically for single jobs? (H2-1) | yes on all 52 preregistered workloads: zero numerical, event or per-cycle differences | differential simulation |
| is the equivalence proved? (H2-3) | **partly; H2-3 is not met.** Converter: complete. Cell: bounded, plus induction at a contingency depth only. Whole engine: **NOT ESTABLISHED** (three timeouts; the structural lemma failed as recorded for tool reasons) | formal |
| register cost (H2-4, T-3) | exactly 8 flip-flops per cell at every size including 64 x 64 | generic synthesis |
| logic cost (T-2) | engine +1.6 %, +2.0 %, about +4 % (8 x 8, 16 x 16, 64 x 64); cell +4.0 % | generic synthesis |
| accumulator feedback depth (T-1) | **trigger FIRES**: accumulator-to-accumulator +12.4 to +13.6 %; longest path into an accumulator +7.3 to +8.6 % | generic synthesis, path classes |
| new critical path (T-4) | no | generic synthesis |
| frequency, area, power | **NOT EVALUATED** | - |

Unfavourable and incomplete results kept in the record: two preregistered induction checks NOT ESTABLISHED; three miter checks TIMEOUT; `control_cone` NOT ESTABLISHED; one 64 x 64 synthesis run failed (repeated once under the preregistered contingency); T-1 fired; tool defects found in the path, count and cone tooling (sections 2 and 3). The longest single check is recorded as 3,600.1 s: the limit is enforced by the runner, which ended the solver 0.1 s after it. The differential simulation ran only after the PE-1.5 Docker regression had passed in the repaired environment (docs/144). The Stage 1 formal obligation stays NOT ESTABLISHED.
