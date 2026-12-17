### 4.1 What the bounds contain

The cover checks at the contingency depths show which behaviours lie INSIDE the shallower bounds (step = cycle at which the solver first reaches the cover):

| cover | meaning | from reset, depth 12 (`cf3_cover_d12`) | reset free, depth 10 (`cf4_reset_cover_d10`) |
|---|---|---|---|
| `c_two_out` | two accepted jobs outstanding in partition 0 at once | step 5 | step 5 |
| `c_full_done` | a FULL job completes | step 6 | step 6 |
| `c_p1_done` | a job of partition 1 (SPLIT) completes | step 6 | step 6 |
| `c_backpress` | an output row transferred after a cycle stalled by `out_ready` low | step 6 | step 6 |
| `c_mode_back` | a mode change after a completed job | step 7 | step 7 |
| `c_rst_midjob` | a reset hits a busy engine | (not in this build) | step 2 |

So the 12-cycle and 10-cycle bounds each contain at least one completed job in each mode, a mode change after a completed job, two outstanding jobs, output backpressure and a reset in mid job; they are not vacuous windows. They contain SHORT jobs only (the earliest completions; KMAX = 4, small m, k, n): long jobs, several jobs in sequence beyond the bound, and anything that needs more than 12 cycles to set up are outside. The solver's logs for the two preregistered cover checks were not kept (an infrastructure gap, closed before the contingency checks ran; docs/132 addition 2), which is why the steps above come from the contingency covers.

### 4.2 What was checked, and what was not

Checked (16 assertions, names in the harness `formal/pe2_s1/mxs_fv.sv`): never both partitions' output valid in one cycle (`g_onehot`); at most three accepted jobs outstanding per partition (`g_bound`); every transferred row carries the tag of the oldest outstanding job of its partition (`g_tag`); `out_last` exactly on that job's final row (`g_last`); `busy` exactly while a job is outstanding (`g_busy`); no output valid when not busy (`g_quiet`); partition 1 ready only in SPLIT (`g_ready1`); `done` exactly one cycle after the final row transfers (`g_done`); the mode changes only with an accepted start (`g_mode`); idle and quiet in the first cycle out of any reset (`g_reset`).

NOT checked formally: any numerical property (operand data is arbitrary and the operand write ports are tied off: assumption E-5, the formal results are about job control only); operand loading and context residency; any size other than R = C = 4, KMAX = 4; anything beyond the bound. NOT checked at all in Stage 1: the engine under a sequencer other than the bench's own (E-4), which is what Stage 7 must reproduce (S-G9); partition-local abort (the existing whole-chain flush is not evidence for it; docs/131 item 8).

### 4.3 Simulation: what the baseline covers and its limits

The 30 runs of the bench's own regression suite (8 x 8, 4 x 4, 8 x 16) and the 14 added runs (8 at 16 x 16 x 128, 6 at 64 x 64 x 128) cover streamed and resident operands, weight and activation reuse, short and irregular K, the bench's `special` operand class (special values as the reference model defines them), SPLIT with independent and shared operands, mode transitions, output backpressure, input stalls, a one-entry FIFO, and reset in mid run in both modes. Limits: one seed per run; the comparison is against the imported reference model of the SAME project (it shows the engine equals its specification, not that the specification is numerically good; numerical quality is the subject of docs/135); the bench's sequencing of loads and starts is an environmental assumption (E-4); 32 x 32 was not run.

### 4.4 Infrastructure findings from Stage 1

| finding | consequence | state |
|---|---|---|
| the runner did not create the build directory's parent | one development simulation run ERROR, counted | fixed before any study run |
| ledger ids were taken from the line count while two runners appended in parallel | no collision occurred; a collision would have mis-paired a result | fixed: ids under a file lock, results paired by (id, key) |
| solver output of cover checks was not stored | cover steps of `f2_cover`, `f5_reset_cover` unknown | fixed; contingency covers added instead of rerunning |
| the monolithic bounded check does not scale with depth at this size (2.3 s at depth 6, 557 s at 12, over 3,600 s at 20) | the preregistered depths were too deep for one solver call; an unbounded result needs strengthening invariants (an inductive proof) rather than more depth | OPEN: a proposal belongs to the preregistration of the next formal work, not to Stage 1 |
