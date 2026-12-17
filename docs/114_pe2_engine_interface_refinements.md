# 114. PE-2 P4: refinements of the existing matrix engine (SPECIFICATION ONLY)

> Status: P4 SPECIFICATION, PROPOSED, CONDITIONAL on docs/116. **No engine RTL was modified and none may be** (owner, docs/111 item 6). Written by
> reading `rtl/matrix/mx_stream.v` (381 lines), `mx_cell.v`, `win2f32.v` at the pinned revision; signal names in `code` are the existing ones. The
> refined engine is called ENG-R here; it would be a NEW module beside the existing one, which stays the reference for single jobs.

## 1. What exists and already supports the requirement

| needed | existing behaviour (read from the RTL) |
|---|---|
| accumulators hold between K-blocks and under stalls | a cell updates `acc` and its flags only when `v_in` (and `en`): idle cycles, stalls and waits change nothing |
| a job's rows protected from another job | `own[r]`: set when a first product enters row r, cleared when the row is drained; `rowconf` / `conflict` stall the partition before a wavefront would overwrite an owned row |
| block maxima per row and column | `ea_max`, `eb_max0`, `eb_max1` per operand context, computed while the block is loaded |
| references held for the drain | per job slot a snapshot `sea`, `seb` taken at launch, used for `ebase` when the row is converted |
| operands of the next block loaded while this one computes | two contexts per buffer, `a_use` / `b_use` |

What does NOT exist: a job that continues another's accumulators (`first_in` = "element index 0" always clears them); alignment to anything but the
loaded block's own maxima; a job without a drain; ownership that outlives a job; any notion of a product.

## 2. Interface refinements (PE2-IF-ENG revision; names are proposals)

| signal (per partition unless noted) | direction | meaning |
|---|---|---|
| `kpos[1:0]` with `start` | in | SINGLE (a job as today), FIRST, CONT, LAST |
| `ref_we`, `ref_sel`, `ref_data[R*8]` or `[C*8]` | in | write the product's row references (A) or column references (B) into the partition's reference registers; accepted only while no product is live there |
| `ref_valid` with `start` (FIRST) | in | the references were written for this product; SINGLE may omit them (then the block maxima are used, as today) |
| `prod_abort` | in | discard the live product: section 5 |
| `prod_live` | out | a product is between FIRST's acceptance and its last row's drain or its abort |
| `blk_done` | out | pulse: the last product term of a non-final block has left the array (FIRST, CONT); `done` keeps its meaning (last row accepted on the output stream) and pulses for SINGLE and LAST only |
| `prod_err[1:0]` | out | METADATA_INVALID (with the block not launched); REFERENCE_INEXACT at finalization (status) |
| `ksum_ovf` | out | the block would take the product beyond KPRODUCT_MAX: not launched, product in error |
| every existing port | | unchanged in meaning; the result bus stays binary32 rows with `out_tag`, `out_last` |

Parameters: `W` 48 to 56 (docs/113); `S` 24 unchanged; new `KPW` = log2(KPRODUCT_MAX) + 1 bits for the product's running K. `KMAX`, `NC`, the write
side and the converter-bank parameters unchanged.

## 3. State added

| state | size at 64 x 64, per partition | written | read |
|---|---|---|---|
| product context: `live`, `err`, `final_pending`, running K (`ksum`) | a few bits + 16 | FIRST launch; each block launch; drain end; abort | launch conditions, ownership, status |
| reference registers `aref[R]`, `bref[C]` | (64 + 64) x 8 bits | `ref_we` (product not live) | deficit computation; block check; `ebase` at the drain |
| running maxima `amax[R]`, `bmax[C]` (for REFERENCE_INEXACT) | (64 + 64) x 8 bits | each block launch | finalization |
| accumulators | 8 more bits per cell (W 56) | as today | converter (56-bit input) |

In FULL mode there is one product context (partition 0, all rows); in SPLIT each partition has one (their rows are disjoint). "One persistent
logical-product accumulator context" (owner) is read as: at most ONE live product per partition, never two interleaved in one partition. Whether SPLIT
with a live product in each half is in the baseline is put to the review (docs/117); the specification allows it and nothing else depends on it.

## 4. Datapaths and state machines affected

| # | where (existing) | today | refined |
|---|---|---|---|
| D1 | `f_h[gi][0] = (xk == 0)`: the `first` flag travelling with a | clears the accumulator at element 0 of every job | `(xk == 0) && blk_first`, where `blk_first` (SINGLE or FIRST) travels down the row chain with the job's shape (one more bit beside `xm`, `xc`) |
| D2 | `tokfirst`, `own`, `rowconf` | ownership taken at a first product, released at the row's drain | taken at the first product of SINGLE / FIRST; a CONT / LAST block does not raise `rowconf` against rows its own product owns; released at the drain (SINGLE, LAST) or by abort. Rows of a live product conflict with every other job as today |
| D3 | `bundle(entry, ea_max[ctx])` in the row and column feeders | deficit against the loaded block's maximum | deficit against `aref` / `bref` when the block belongs to a multi-block product (or a SINGLE with references); against the block maximum otherwise. A multiplexer per row and per column in front of the existing subtract-and-saturate |
| D4 | `launch` | staged job launches when the previous job's row 0 is about to be final (`scd <= 1`) and the head feeder is free | SINGLE / FIRST after a drained job: as today. CONT / LAST: when the head feeder has issued the previous block's last element (the existing `!hv || hk + 1 == hkl` term) - the interval per non-final block is k, not k + n - 1. FIRST additionally waits until the previous job no longer needs its `sea` / `seb` and until `ref_valid`. Every launch of a multi-block product: the block check D5 passed and `ksum + k <= KPRODUCT_MAX` |
| D5 | (new) block check at launch | - | for the rows i < m and columns j < n of the block: `ea_max[ctx][i] <= aref[i]`, `eb_max[ctx][j] <= bref[j]`; R + C 8-bit comparators per partition, evaluated on registered values in the launch cycle or the one before (a timing choice for P5). Fail: no launch, `prod_err` |
| D6 | job slots (`sv`, `scd`, `sel`, `dr`) and the drain | every job allocates a slot and drains its rows | a non-final block allocates no drain: `blk_done` after k + n - 1 + (m - 1) enabled cycles (its last term has left row m - 1). LAST allocates a slot exactly as a job; its snapshot `sea` / `seb` is taken from the references |
| D7 | `ebase = ea + eb - 268 - S` | from the slot's snapshot | unchanged formula; the snapshot holds the references (D6) |
| D8 | `mx_cell` | `acc` of W bits; shift literal 24 | `acc` of 56 bits; the alignment datapath unchanged (S = 24) |
| D9 | `win2f32` | W-generic | instantiated with W = 56; its leading-one search and shifter are 8 bits wider |
| D10 | `mode_ok` / `mode_flush` | mode changes only when nothing is staged or in flight | and only when no product is live |
| D11 | `busy`, `ready` | per partition | `ready` additionally refuses a FIRST / SINGLE while a product is live in the partition and a CONT / LAST while none is; a refused start is the sequencer's error (it must not happen: guarantee S-G7 of docs/115) |

Product state machine (per partition): IDLE -(FIRST launched)-> LIVE -(CONT launched)*-> LIVE -(LAST launched)-> FINAL -(last row accepted)-> IDLE.
From LIVE or FINAL: `prod_abort` or an error -> FLUSH (the valid chains of the partition are cleared as `mode_flush` does today, the rows' `own` bits
cleared, a FINAL slot invalidated, rows not yet accepted on the output are dropped) -> IDLE. SINGLE never leaves IDLE and uses the existing slot machine.

## 5. Abort, reset, pause

- **Reset** (`rst_n`): as today everything is cleared; a live product is gone without any output. The sequencer owes the completion (docs/115).
- **`prod_abort`**: the FLUSH above; takes effect within the partition's pipeline length; the engine emits no further row of that product; rows already
  accepted on the output stream are the result path's to discard (docs/112 section 9).
- **Pause / resume**: no engine function. Between blocks the product waits in LIVE for as long as the next `start` takes; inside a block `stall` and
  `conflict` gate `en` as today. Backpressure of the drain acts only in FINAL.

## 6. Compatibility requirement for single jobs

**ENG-C1.** With `kpos` = SINGLE and no references on every start, ENG-R is cycle-identical and bit-identical to `mx_stream` at every output, for every
parameter set the existing engine is used with. (With S = 24 the wider accumulator cannot change a single job's result: the integer sum is the same
and fits both widths.) ENG-C1 is what lets every existing PE-1.x record remain evidence about the engine inside PE-2; it is a verification obligation,
not yet evidence.

## 7. Verification obligations the refinement creates (none discharged; all PROPOSED)

| id | obligation | kind expected |
|---|---|---|
| ENG-V1 | ENG-C1: equivalence with the existing engine under SINGLE | equivalence check on reduced sizes, and the existing regression suites unchanged |
| ENG-V2 | no accumulator overflow: invariant |acc| <= (terms accumulated) x 65,025 x 2^24 and `ksum` <= KPRODUCT_MAX | inductive invariant per cell with the product counter |
| ENG-V3 | rows of a live product are written only by that product's blocks; no drain before LAST; ownership released exactly once | inductive, extending the existing ownership reasoning |
| ENG-V4 | partition, order and stall invariance: the converted rows equal the reference model's for the same operands and references, for every K partition and stall pattern | simulation against an extended software reference; formal at small size for stall invariance |
| ENG-V5 | soundness of the block check: no element with exponent above its reference reaches a cell (no negative deficit) | inductive from D5 and the reference registers' stability |
| ENG-V6 | references are stable while a product is live | structural |
| ENG-V7 | exactly one drain per product; `blk_done` exactly once per non-final block; `done` exactly once per SINGLE / LAST | inductive, with the sequencer's accounting (docs/112 X-invariants) |
| ENG-V8 | abort and reset leave no owned row, no valid slot, no travelling valid; a new product after an abort starts from zero | inductive from the FLUSH state |
| ENG-V9 | SPLIT: a product in one partition is unaffected by jobs in the other (incl. `shared_b1`) | existing FULL / SPLIT argument, re-established |

These join the inherited gates; ENG-V3 and ENG-V7 are further instances of the cross-component accounting requirement PE2-R-08.

## 8. Risks named (no physical claim)

The reference multiplexers (D3) and the block check (D5) sit on paths that today run from operand-buffer read to the cell's deficit input: the engine's
feed path is where AC-76's unexplored full-scale path attribution matters; 8 more accumulator bits lengthen the cell's adder and the converter's
leading-one search. Whether any of this needs a pipeline stage is a P5 / physical-feasibility question; nothing here is a timing or area result.
