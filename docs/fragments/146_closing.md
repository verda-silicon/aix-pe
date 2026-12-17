## 5. What stays open after Stage 2

| item | status |
|---|---|
| Stage 1 formal obligation (the engine's interface assertions at the preregistered depths, HF-1) | **NOT ESTABLISHED**, unchanged. Differential equivalence does not establish correctness of the historical baseline |
| whole-engine control-preservation miter (three checks) | TIMEOUT, preserved, not rerun |
| `cell_induction`, `bound56_induction` at the preregistered k = 1 | NOT ESTABLISHED, preserved; contingency k = 2 ESTABLISHED; owner to decide whether that satisfies the intent |
| `control_cone` | NOT ESTABLISHED as recorded (tool defects); content shown by post-processing only |
| T-1 (accumulator feedback depth) | FIRED; needs a timing-capable evaluation, not available here |
| physical timing, area, power; the owner's physical targets | NOT EVALUATED |
| AC-76 | not closed |
| W = 64; Architecture B; product continuation; metadata; flush; sequencer; L1 and system | not implemented, not studied here |
| production default | W = 48, unchanged; nothing under `rtl/` was written or changed |
| CI | NO RESULT — ACCOUNT BILLING REFUSAL; local runs are not CI evidence |

Stage 3 is not started.
