# 110. PE-2 Gate B submission (end of P2 and P3)

> Status: SUBMISSION FOR REVIEW. **Stopped at Gate B.** Not started and not authorized: P4, P5, PE-2 RTL implementation, any formal or synthesis campaign.
> PE-1.5 is unchanged: CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN; its production defaults, contract texts, RTL and the tag
> `pe1_5-conditional-closure` are untouched (a unit test compares them with the tag); `aix-arch` was read at `main` `279919eb` and not modified.
> **OBSERVED** below means measured on the RTL of the existing pinned subsystem or computed from its records; **PROJECTED** means a model result that
> involves a mechanism no RTL has. No PE-2 RTL exists; nothing about PE-2 is RTL-validated.

## 1. What is submitted (docs/105 item 11)

| item | where |
|---|---|
| analytical model and results | `model/pe2/analytical.py` (`pe2-a0.1`); docs/107 section 4; `results/pe2/analytical_*.{csv,json}` |
| cycle-model specification and implementation | docs/102 (abstraction), `model/pe2/cycle.py` (`pe2-m0.2`: a subclass of the unchanged Model V2) with its assumptions in the file header; docs/106 additions |
| baseline reproduction and validation results | docs/107 sections 2, 3; `results/pe2/baseline.json`, `val_D.*`, `val_H.*`, `raw/` |
| independent holdout results by scale | docs/107 section 3 |
| failed thresholds and model limitations | section 3 below |
| DSE results and Pareto tradeoffs | docs/107 section 5; `results/pe2/dse.csv`, `dse_plan.json` |
| recommended accumulator contract | docs/108; section 4 below |
| recommended command-interface semantics | docs/109; section 4 |
| recommended context and queue architecture | section 4 |
| required changes to existing engine RTL | docs/108 section 5; section 5 below |
| upstream architecture discrepancies | section 6 |
| updated inherited-obligation register | docs/101 section 5 |
| budget and reproducibility records | docs/107 sections 1, 6; `results/pe2/ledger_rtl.jsonl`, `ledger_dse.jsonl`, `manifest_D.json`, `manifest_H.json` |
| architecture decisions requested for P4 | section 7 |

## 2. Results in brief

| | result | class |
|---|---|---|
| baseline | 16 of 16 recorded runs reproduced cycle for cycle on the read-only snapshot of the pin | OBSERVED |
| the candidate below 64 x 64 | 68 new runs (D 36, H 32) at 8 x 8, 16 x 16, 32 x 32 and 64 x 64; every one passes its L0 and L1 content checks | OBSERVED (the first such runs) |
| cycle model, independent holdout | 8 x 8: mean 0.88 %, worst 2.45 % (8 runs). 16 x 16: 1.01 %, 3.22 % (10). 64 x 64: 1.56 %, 8.40 % (14). Per-run and per-scale thresholds met at each; no pooling | OBSERVED against RTL; the reference mode is RTL-CORRELATED at these three scales |
| analytical bounds | hold on 80 of 80 records; compute binds 56, latency hiding 23, external bandwidth 1 | OBSERVED against RTL |
| operand contexts | two are necessary (one costs up to 74 %) and sufficient (three and four change nothing) | PROJECTED (context counts other than two) |
| tile-sequencing policy | a lookahead sequencer never reorders on these workloads: no gain | PROJECTED |
| in-flight operations and credits | must grow with external latency: four in flight and four credits at latency 128, eight and sixteen at 512, to stay near the latency-0 time | PROJECTED beyond the validated points (2 or 4 in flight, 2 to 8 credits) |
| K-block size | smaller K-blocks are slower under every mechanism; K-blocks should be as large as KMAX allows | PROJECTED |
| accumulation mechanism | engine-resident accumulation is the fastest (K = 512 in blocks of 128: 4,600 cycles against 5,286 with conversion per block and 6,474 with an accumulator-precision spill) | PROJECTED |

## 3. Failed thresholds, deviations, model limitations

- **No pre-registered threshold failed on the holdout.** On DEVELOPMENT data Model V2 as it was missed the per-scale threshold at 8 x 8 (3.19 % against
  3 %); one constant (`SYS_START = 30`) was added from development data, the model was frozen, and only then was the holdout compared.
- **Stall-attribution expectation (within 5 points on 80 % of the runs): met; the misses are in one class**, the gated external interface at 64 x 64,
  where on some runs the model assigns waiting to operands that the RTL assigns to read-outs (up to 25 points of the cycles) while the total is within
  3 to 8 %. Queue-occupancy maxima agree for outstanding requests on most runs and disagree often for the reorder store and the receive FIFO (docs/107
  section 3): the model is not a predictor of buffer levels.
- **32 x 32 is not validated** (two development runs, no holdout). **Binding credits at long latency** were covered in development only (up to 8.7 %).
- **Deviations from the Gate A documents**, each recorded before execution in docs/106: reduced-scale instances are newly generated no-vector bases
  (six of the eight existing 8 x 8 bases depend on the vector client, which the model does not represent); the baseline's 16 x 16 runs are PE-1.4
  closure runs with the L1, not "matrix-only" runs; three statements of the Gate A documents were corrected (section 6 and docs/106 section 1).
- **What no result here can support:** any claim about PE-2 RTL; area, timing or power; safety or progress properties (OB-2, OB-3, OB-8 are untouched);
  the behaviour of a sequencer, of more or fewer contexts, or of K-block accumulation on RTL.

## 4. Recommendations (for decision; each names its evidence class)

**Accumulator contract (docs/108).** Mechanism M-RES: engine-resident accumulator state across the K-blocks of a product, one conversion at
finalization. Alignment R-COMMON: the product's row and column reference exponents are the maxima over the whole inner dimension, so the result is
independent of the K partition and bit-identical to one long job (BY DERIVATION from the pinned window definition; not simulated). S, the fraction
bits, from the pinned formula applied to the largest product K. M-SPILL only if products must be interruptible. M-0 (single job) remains the baseline;
conversion per block (M-B32, the pinned architecture's rule) and export (M-EXP) remain references. Performance ranking: PROJECTED.

**Command-interface semantics (docs/109).** Four command kinds: CONFIGURE; PREPARE / RELEASE (operand residency that outlives one execution);
EXECUTE (an execution descriptor whose FIELDS carry the operands, the K-block position and product identity, the result destination and seal policy, and
local dependencies); CONTROL (abandon, flush); one completion record per accepted command. The phase-4 instruction model is the semantic source for
queues per partition, PRE / POST synchronization and precise completion; continuation and finalization have no phase-4 counterpart. Semantics only.

**Context and queue architecture.** Keep TWO operand contexts per buffer (the existing engine): one is too few, more buy nothing (PROJECTED, consistent
with the engine's design intent). Keep the tile order of the command stream: a reordering sequencer is not justified by any workload tried (PROJECTED);
the sequencer's value is in issuing transfers, ownership operations and tiles from accepted commands, not in reordering. Keep the L1's outstanding-request
limits (no sensitivity). Make the external-service in-flight limit and the credit count CONFIGURATION that scales with the external latency (the
bandwidth-delay requirement, docs/107 section 4): the candidate's 2 in flight and 4 credits suit latencies up to about 100 cycles only; this is an input
to the external-service contract PE2-IF-EXT, and it restates the cliff PE-1.5 recorded. K-blocks as large as KMAX.

## 5. Required changes to existing engine RTL (none made; none authorized)

> ERRATA (added at the P4 review; docs/113 section 8): S is a literal in `mx_cell`'s datapath, not a free parameter; the proposal is now to keep S = 24
> and widen the accumulator (W 48 to 56), which changes every cell's accumulator width. The 4,600-cycle figure excludes all metadata costs.

For the recommended contract (M-RES with R-COMMON), by reading `rtl/matrix/mx_stream.v`: (1) job control: a CONTINUE attribute so that a non-final
block does not drain and its accumulator rows stay owned until the product's last block; (2) the block-exponent reference registers take the product's
references instead of recomputing them per job; (3) the fraction-bit parameter S chosen for the largest product (a parameter today). No change of
`mx_cell`'s datapath. For M-SPILL in addition: an unconverted drain, an accumulator preload path into `mx_cell`, a wider result path. For R-RUNNING in
addition: an accumulator shifter per cell. The size of these changes is not estimated; that is P4 work, and no physical claim is made.

## 6. Upstream architecture discrepancies (reported; `aix-arch` not modified)

| id | discrepancy or gap | kind |
|---|---|---|
| AD-1 | PE-local accumulation across K-blocks (required for PE-2) has no mechanism in the pinned architecture or the engine | GAP |
| AD-2 (corrected) | the pinned architecture DEFINES K tiling: "Blocks are combined in binary32" (docs/42); the owner requires accumulator precision across K-block boundaries. docs/100 had wrongly called this "not stated" | **DISCREPANCY** between the owner's PE-2 requirement and docs/42 |
| AD-2b | the pinned window has growth bits for K <= KMAX only; a product of larger K needs S reduced by the pinned formula (or overflow becomes possible) | consequence of AD-2; a numerical decision |
| AD-3 | no command set or completion semantics for a streaming PE exists upstream | GAP |
| AD-4 | the external-service contract exists only as the stand-in agent's proof assumptions; the in-flight and credit requirement against latency is not an upstream requirement | GAP |
| AD-5 | the provisional roadmap places commands and K-blocking in later phases | superseded by docs/99 |
| AD-6 (new) | the reference exponents of a product over its whole K (needed for R-COMMON) are not part of any operand format upstream | GAP, if R-COMMON is selected |

## 7. Architecture decisions requested for P4

1. **Accumulation mechanism and alignment rule:** M-RES with R-COMMON as the default? Is interruptibility of a product (hence M-SPILL) required?
2. **The numerical decisions of docs/108:** the largest product K to support; S static or per product; where the product-wide reference exponents
   come from (operand metadata or a pre-pass); acceptance that a single-block result can change if S is lowered statically.
3. **Engine RTL changes:** is the change set of section 5 admissible for P4 specification (still no implementation)?
4. **Command interface:** the four command kinds and the field-against-command split of docs/109; the descriptor-issuer guarantees of docs/109
   section 5 as requirements of the sequencer.
5. **Contexts, policy, queues:** two contexts; in-order sequencing; the in-flight limit and credits as latency-scaled configuration.
6. **Scales for P4 and P5:** 64 x 64 primary; whether 32 x 32 is to be validated (it has no holdout run); how reduced-scale configurations (different
   word widths) are to be treated in the implementation contract.
7. **The upstream discrepancies of section 6:** in particular AD-2, which needs an architecture-level decision outside this repository.
8. **Inherited obligations:** confirmation of the AC-75 assessment (docs/101 section 5); whether the new reduced-scale runs are to be mapped to AC-73.
9. **Authorization of P4**, or changes to it.
