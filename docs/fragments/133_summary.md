## 0. Summary

| question | result | evidence class |
|---|---|---|
| HS-1: do all 44 preregistered simulation runs pass on the pinned engine? | **MET: 44 of 44 PASS**; every drained row bit-identical to the imported reference model; no protocol assertion of the bench fired | simulation, one seed per run, three array sizes (up to 8 x 16, 16 x 16 x 128, 64 x 64 x 128) |
| HF-1: do the 16 interface assertions hold to the preregistered depths (20 cycles from reset, 16 cycles with reset free)? | **NOT ESTABLISHED: both checks reached the 3,600 s limit (TIMEOUT).** Neither was run again. No assertion failed in either; a timeout says nothing more | none at these depths |
| contingency (docs/132 additions 1 and 2, recorded before execution): the same assertions at shallower bounds | **ESTABLISHED: 12 cycles from reset (557.2 s); 10 cycles with reset free (138.4 s)** | bounded model check from reset, at R = C = 4, KMAX = 4; NOT inductive, NOT unbounded |
| HF-2: are the covers reached, is the canary found? | **MET**: 5 of 5 covers (6 of 6 with reset free) at the preregistered depths and again at the contingency depths; the deliberately false property is found | non-vacuity |
| HF-3 (expectation only): is the plain induction inconclusive? | the induction (k = 8) reached the 3,600 s limit: TIMEOUT. Not conclusive either way | none |

**What Stage 1 therefore says.** The numerical behaviour, job lifecycle, reset behaviour and FULL / SPLIT behaviour of the existing engine are reproduced in simulation with no failure, and their hashes are recorded as the identity baseline for later stages. The interface guarantees (ENG-V) are machine-checked ONLY as a bounded property of a reduced instance, for the first 12 cycles after reset (10 with resets at arbitrary times). They are NOT proven for all reachable states. **The preregistered formal acceptance criterion HF-1 is not met; Stage 1 is submitted with that criterion open, not as a pass.** Whether the shallower bounds are sufficient for the purpose of a baseline is the reviewer's decision.

**Failed and inconclusive runs (all preserved in the ledger):** one development simulation run ERROR (a defect of the runner, fixed); three formal TIMEOUTs (`f1_bmc`, `f4_reset_bmc`, `f6_induction`), 10,800 s of the 12,235 s of solver time used.
