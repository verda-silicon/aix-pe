# 106. PE-2 P2 and P3: plan and pre-registration, recorded before execution (docs/105)

> Status: PLAN, written before any run of P2 or P3. What was done before it: reading of pinned sources, creation of a read-only snapshot of the pin, and
> PLANNING PROBES (workload files generated with the pinned planner, no simulation), whose findings are in section 1 because two of them correct
> statements of the Gate A documents. Nothing here is a result. Additions to this plan are appended, each before the run it concerns.

## 1. Corrections of the Gate A documents, found before execution

| # | statement of the Gate A documents | what is actually the case | consequence |
|---|---|---|---|
| E-1 | docs/100 AD-2: what the result of a multi-K-block product must be "is not stated" in the pinned architecture | **It is stated.** aix-arch `main` docs/42 ("K tiling"): "part of the contract. Blocks are combined in binary32, so one K = 128 block and two K = 64 blocks can differ in the last bit. The compiler fixes the tiling per kernel." | the upstream finding changes kind: not a gap but a **DISCREPANCY** between the pinned architecture (K-blocks combined in binary32, i.e. after conversion) and the owner's PE-2 requirement (accumulator precision preserved across K-block boundaries; no low-precision conversion at intermediate boundaries; docs/105 item 1). Reported at Gate B; `aix-arch` is not modified |
| E-2 | docs/100 section 6, docs/101 (AC-73), docs/103: "no residency workload for the candidate exists at reduced scale; every base of the arena planner is 64 x 64" | bases at 8 x 8 (`r8_*`, `h8_*`) and 16 x 16 (`kx16_*`, `r16_*`, `cx16_*`, `h16_*`) exist in the PE-1.4 suites, and the pinned arena planner PRODUCES candidate plans for them (probe: 8 of 8 tried at 8 x 8, 6 of 6 at 16 x 16; no simulation). What does not exist at reduced scale: the revisit families whose working set exceeds the L1 (they are generated at 64 x 64 only), any 32 x 32 base in the L1 flow, and any RUN of the candidate below 64 x 64 | reduced-scale validation needs no new generator for stream, weight, result and irregular workloads; a capacity-bound class at reduced scale needs a smaller L1 capacity as a CONFIGURATION (no RTL change). AC-73's record is not changed by this: it stays PARTIALLY SATISFIED until reduced-scale candidate runs with content checks exist and the owner decides |
| E-3 | the scales of the bases differ in more than the array: 8 x 8 bases use 4 L0 banks of 8-byte words and KMAX 16; 16 x 16 bases 8 banks of 16-byte words and KMAX 128; 64 x 64 bases 8 banks of 64-byte words | by reading the generated workloads' hardware sections | every result states the complete configuration of its scale; nothing is called "the same design at another size" |

## 2. Sources, snapshot, records

- **Snapshot:** a git worktree of the tag `pe1_5-conditional-closure` (`be36f63`) at `build/pin_pe1_5`, its source directories made read-only. Every RTL
  simulation of this stage is built and run from it, with ITS tools; `git status` of the snapshot must be empty before and after every block (recorded).
- **New files** (this repository's `main`, never the snapshot): `tools/pe2_run.py` (the runner: workload and configuration files, calls into the
  snapshot's tools, raw results, ledger), `model/pe2/` (the PE-2 models), `results/pe2/` (manifests, raw results, ledgers, reports).
- **Ledgers:** `results/pe2/ledger_rtl.jsonl`: one line per RTL simulation attempt (id, budget line, manifest, start, wall time, outcome, cycles),
  failed and aborted ones included. `results/pe2/ledger_dse.jsonl`: one line per distinct cycle-model DSE configuration (hash of the configuration).
  Model runs on the D and H workloads are recorded with the model version and are not DSE configurations.
- **Manifests:** one per block (`results/pe2/manifest_<block>.json`), committed BEFORE the block's runs: instances with workload hash, complete
  hardware configuration, external setting, and for H the model version to be evaluated.

## 3. Baseline reproduction (16 runs; before any new data)

| id | runs | what | pass condition |
|---|---|---|---|
| B2 | 8 | `XG1__<base>__candidate__steady` for the eight 64 x 64 bases, through the snapshot's `tools/pe1_5f2.py` | total cycles and content checks IDENTICAL to `results/pe1_5f2/xg1.csv` |
| B3 | 4 | `XG4__kx64_stream__xlat32_fw2_cr2`, `XG4__kx64_stream__xlat128_fw2_cr8`, `XG4__kx64_stream__xlat512_fw2_cr2`, `XG4__kx64_stream__xlat128_1rw` (one row of four configuration classes of V2's holdout) | identical to `results/pe1_5f2/xg4.csv` |
| B4 | 4 | the recorded 16 x 16 runs `e1r_r16_m16_fresh_physical_width_c`, `_DONO2`, `_DONO1`, `_DONO2_INGNI2`, through the snapshot's `tools/pe1_4c_dse.py`. (docs/103 called these "matrix-only points of stage b": they are PE-1.4 closure runs WITH the L1, reused by stage b's calibration; same four runs, described correctly here) | total cycles identical to the recorded 875, 902, 1179, 1177 |

A difference stops the plan and is reported before any D or H run. Wall time per run is recorded; if the D and H matrices would exceed 24 machine-hours
by these timings, the plan stops and the figure is reported.

## 4. Coverage required by the owner, mapped onto the seven classes (the matrix of docs/103 is NOT replaced)

| required coverage | class and cells of docs/103 that carry it | how the instance is chosen |
|---|---|---|
| compute-bound execution | W-STREAM, W-WEIGHT at steady external service (D-a, H-a) | bases with operands resident or cheap to load (`kx*_weights`, `*_resident`) |
| L1-bandwidth limits | W-RESULT (D-a, D-c, H-a, H-c); single-port banks (D-c, H-c) | `kx*_result_heavy`; `L1TP = 0` |
| external-bandwidth limits | W-EXT with a narrow or gated link (D-b "gated", H-d) | external settings `64 steady`, `256, half of every 4,096` |
| external-latency limits | W-EXT with request latency (D-b, H-b) | latency 128 (D), 64 and 256 (H); credits 2 (D), 4 and 8 (H) |
| multi-K-block accumulation | W-KBLK | MODEL ONLY: no RTL run can exist |
| irregular and tail tiles | INSIDE W-STREAM: one instance per scale in D-a and in H-a is an irregular or small-M base (`r8_irregular_red_b4`, `h8_n5_red_b4`, `r16_m1_fresh`, `r16_m3_fresh_heldout`, the `irregular` family at 64) | chosen in the manifests; the cell counts of docs/103 are unchanged |
| contention and backpressure | W-EXT gated and credits 2 (D-b), single-port banks (D-c, H-c), W-RESULT | as above |

W-RESID below 64 x 64: a revisit-type base (`kx16_weights`, `r16_proxy_grouped_expert`, `h8_weight_post_b4`) with the L1 capacity reduced by
configuration so that its working set does not fit. If no reduced-capacity plan can be made for a scale, that cell is reported as a blocker and not
replaced. 32 x 32 (D-d, optional): no base exists in the L1 flow; D-d is attempted only if a 32 x 32 base can be prepared with the pinned generators
without RTL or schema change; otherwise it is reported NOT RUN (optional scale).
The 8 x 8 bases carry a synthetic vector client, which the cycle model does not represent; they are derived WITHOUT the vector operations for the model
validation (a workload-file option of the pinned tools), and that is stated with every 8 x 8 result.

## 5. Counter-validation methodology (defined before the development runs)

Cycle thresholds decide validation (per run at most 10 %; per scale mean at most 3 %; no pooling). Counters are compared in addition, on every D and H run:

| counter group | RTL counter (harness) | model counter | comparison and pre-registered expectation |
|---|---|---|---|
| traffic | words read and written per L1 port, bank reads and writes | `dma_in_words`, `dma_out_words`, `ext_words_refilled`, `ext_words_drained`, `l1.bank_reads`, `l1.bank_writes` | EQUAL on every run (traffic is determined by the plan); every mismatch is listed |
| stall causes | cycles the sequencer waits for operands (`wait_dma`), for a read-out (`wait_read_out`) | `sequencer_wait_operand`, `sequencer_wait_read_out` | difference as a percentage of the run's RTL cycles; expectation: within 5 points on at least 80 % of the runs; reported per scale, misses listed |
| compute occupancy | useful MACs / (peak x cycles) | `matrix_utilisation` | follows from the cycle error (useful MACs are equal); reported |
| queue occupancy | per port: largest outstanding reads and writes, largest reorder-store and receive-FIFO level | `l1.read_outstanding_max`, `write_outstanding_max`, `read_store_max`, `receive_fifo_max` | fraction of runs with equal maxima, and the largest difference; REPORTED, no threshold |
| L1 waits | bank-wait, window-wait and FIFO-full cycles per port | `l1.read_bank_wait`, `write_bank_wait`, `read_window_wait`, `write_fifo_full` | reported as differences; no threshold |

A counter the harness does not report for a configuration is listed as not available, not as agreeing.

## 6. The models

- **`pe2-a0` (analytical, P2):** `model/pe2/analytical.py`, using the pinned `model/analytical` functions unchanged; the five limits of docs/102 with
  the P2 items of docs/105 item 9 (accumulator storage and traffic, bandwidth-delay product, context and outstanding-request requirements, scaling).
- **`pe2-m0` (cycle level, P3):** `model/pe2/cycle.py`. Its memory, engine and external components are Model V2's, imported UNCHANGED (a subclass; no
  edit of `model/cycle/`). In its reference mode (the workload's tile order, two contexts, single-job tiles) it IS V2 applied at the scale of the
  workload: that mode is what the D and H runs validate, per scale. Extensions, each a separately identified option of the subclass and each MODEL-ONLY:
  operand-context count; tile-sequencing policy; K-block continuation and accumulator residency; outstanding-request and credit capacities beyond the
  validated points.
- **Prediction classes** (owner): RTL-CORRELATED: the reference mode at a scale and configuration class in which it met the thresholds on H.
  COMPONENT-CORRELATED: a configuration whose components are each inside a validated domain but whose combination was not run on RTL. MODEL-ONLY:
  anything involving behaviour no RTL has (sequencer policies, context counts other than 2, K-block continuation, accumulator residency).
- **Freeze before H:** the model version evaluated on H is tagged in the H manifest before H's runs are compared; a later change makes a new version
  that H does not validate.

## 7. Numerical contract of K-block accumulation (P3 deliverable; method)

Derived from the pinned definition (aix-arch docs/42: 48-bit two's-complement window, S = W - 1 - 16 - log2(KMAX) fraction bits, alignment to the block
maxima of row and column, truncation toward zero below the window, ONE rounding to binary32 at the end, sticky special-value flags) and from the existing
engine (`rtl/matrix/mx_stream.v`, `mx_cell`). The contract states each item of docs/105 item 1 and, per candidate mechanism, where it departs from the
single-job result. No new accumulator format is introduced: the candidates keep the window and its flags and differ in WHEN the window is aligned and
WHERE it resides between K-blocks. No numerical experiment on RTL is possible (no RTL accumulates across K-blocks); statements are by derivation from the
definition and are labelled so.

## 8. Bounded DSE (model only; at most 512 distinct configurations)

Order: analytical screening of each factor on the five limits first; the cycle model only where the screening shows a factor can change the binding
limit. One-factor-at-a-time around the candidate, then the pairwise interactions the screening names; no Cartesian product. Factors: operand-context
count; outstanding-request capacity (channel limits and agent in-flight); credits; external latency; read latency; K-block size; accumulator residency
strategy; tile-sequencing policy; at 64 x 64 (primary) and, for trends only, 16 x 16. Every configuration is hashed and entered in the DSE ledger
before it is run; a repeated hash is not a new configuration. Reported: Pareto fronts over utilization, runtime, traffic, storage requirement and a
QUALITATIVE implementation-complexity class; no area or timing claim.

## 9. Stop rules

A failed baseline reproduction; a scale that cannot be built without RTL change (that branch stops, reported); 96 RTL runs or 512 DSE configurations
reached; contingency recorded before use. No formal run, no synthesis run, no RTL or schema change, no change of `model/cycle/`, `model/analytical/`,
of any PE-1.5 record, contract or default.

## 10. Additions, each recorded before the runs it concerns

**Addition 1 (after the baseline reproduction, before the development manifest).**
- **Baseline reproduction: 16 of 16 runs IDENTICAL** to their records (`results/pe2/baseline.json`; 4 to 46 s per run), so the D and H matrices are
  far inside the 24 machine-hour cap.
- **Planning probes at 8 x 8** (no simulation): six of the eight existing 8 x 8 bases have tiles that WAIT FOR VECTOR OPERATIONS and cannot be
  derived without the vector client, which the cycle model does not represent (its documented scope). Using them would test the model on behaviour it
  declares outside its scope. **Decision, made here before any D or H run:** the reduced-scale instances of both matrices are NEW bases generated with
  the snapshot's own generator (the imported aix-arch generator and the PE-1.3 architecture point, exactly as `tools/pe1_4c_wl.py` uses them) from tile
  specifications written in `tools/pe2_blocks.py`: no vector client, the array size and the tile shapes scaled, development and holdout variants with
  different seeds, shapes and counts. A probe showed that this generator and the pinned planner produce candidate plans at 8 x 8 and at **32 x 32**
  (so D-d, the optional scale, can be attempted). At 16 x 16 the development instances are the existing `kx16_*` bases where the class exists; the
  holdout instances are generated. At 64 x 64: development on stage f.2's bases; holdout on bases no candidate run has used (H2 families, the RV-held
  set, the closure's `cx64` set). The vector-dependent 8 x 8 bases are NOT run: no cell of docs/103 is dropped by that.
- **W-RESID below 64 x 64:** a revisit-type specification on an L1 whose depth is the SMALLEST of 1024, 512, 256, 128, 64, 32, 16 words per bank for
  which the pinned planner makes a plan (a rule, applied by the manifest tool; the depth chosen is recorded per instance).
- **The irregular / tail-tile coverage** is carried by the W-STREAM cell of D-a and of H-a (class tag W-IRREG in the manifests); D-b and H-b carry
  regular W-STREAM instances.
- **Every scale has its own memory organisation** (8 banks of R-byte words with this generator: 8, 16, 32 and 64 bytes): stated with every result.
- **An instance the planner cannot plan** is recorded in the manifest as a blocker and is not replaced.

**Addition 2 (after the development block, before the holdout manifest).**
- **Development block D: 36 of 36 runs executed and passed their content checks** on the pinned RTL (8 x 8: 10, 16 x 16: 14, 32 x 32: 2, 64 x 64: 10;
  records `results/pe2/raw/`, `val_D.csv`). These are the first runs of the candidate below 64 x 64.
- **One change of the model from development data.** Model V2 applied at the reduced scales was low by a CONSTANT of about 30 cycles on every run in
  which the system side refills (8 x 8 mean absolute error 3.19 %, above the 3 % per-scale threshold; 16 x 16 1.02 %; 32 x 32 0.88 %; 64 x 64 2.22 %).
  The PE-2 model gets ONE constant that V2 does not have: `SYS_START`, the system side issues no operation in the first SYS_START cycles (attributed
  to the candidate's start-up: port opening, valid configuration, first region control; the attribution is by reading, the value is CALIBRATED on D:
  among 0, 20, 24, 28, 30, 32, 36 the value 30 gives the smallest error at every reduced scale and makes the two 32 x 32 runs exact).
  `SYS_START = 30`; model version `pe2-m0.2`. With it on D: 8 x 8 mean 1.18 % (worst 3.46 %), 16 x 16 0.97 % (3.49 %), 32 x 32 0.00 %, 64 x 64
  2.25 % (8.66 %). Model V2 itself is unchanged; `pe2-m0` with SYS_START = 0 is asserted equal to V2 on every run.
- **Freeze.** `pe2-m0.2` is the version evaluated on the holdout block. The holdout manifest names it. H is evaluated ONCE; nothing in the reference
  mode is changed after H's runs are compared, and if a later version exists H does not validate it.
- **Known weak classes on D, not repaired:** binding credits (2) at long latency, where the model is high by up to 8.7 % (V2's known pessimism: it
  holds a credit from an operation's start); a gated interface, where it is low by up to 6.7 % and the split between waiting for operands and waiting
  for read-outs is wrong on one run by 22 points of the cycles. Counter comparison on D: traffic equal on 36 of 36; operand-wait within 5 points on 34.
