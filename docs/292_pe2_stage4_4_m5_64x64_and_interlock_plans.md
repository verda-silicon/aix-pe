# 292. PE-2 Stage 4.4: M-5 at 64x64 and the loader-interlock lemmas (PLANS, NOT EXECUTED)

> Status: **PLAN for subsequent authorization** (owner, docs/290 section 3). Nothing here is preregistered, built or run. No allocation is spent. Every model named here needs its own preregistration and an independent review before its first execution. E2 `b1e0f11`, unchanged.

## 1. M-5 at 64x64: a symbolic-index compositional route

### 1.1 Why the Stage 4.3 model timed out

`s42_m5c_base_64x64k128` (TIMEOUT at 100 s, depth 4) asserted every pair relation of the row chain (`m5_ch_v`, `m5_ch_b` for all 63 row pairs) and of the symbolic row (`m5_q_v`, `m5_q_b` for all 63 column pairs). It also kept a 17-bit ghost register for every row stage and every column position: 3R + 2(R − 1) + 2 + C + 3(C − 1) + 4 = 577 assertions over 128 ghost registers, on the full 64x64 engine. The route below keeps the engine whole and slices only the ghosts.

### 1.2 Index induction (the composition)

Both chains are shift structures: row stage r takes row stage r − 1 on an enabled cycle, and column position l takes position l − 1. A property P(r) of row stage r is therefore not self-inductive at a single symbolic index. Its next value depends on stage r − 1, which is a **cross-entry read**.

The route is **induction on the index**:
- **(I-0) base index.** P(0) is proved directly (row 0, the head's row, and row H for partition 1 in SPLIT), at the symbolic index's base value.
- **(I-r) step index.** For a symbolic r* ≥ 1 (anyconst, 1 ≤ r* < R): ASSUME □P(r* − 1) and ASSERT □P(r*).
- **Composition (paper, well-founded on r).** □P(0), and for every r ≥ 1, □P(r − 1) → □P(r). By induction on r, □P(r) holds for every r.
  - It is not circular. The assumption at r* − 1 is discharged by the same proof at the smaller index.
  - The base index is proved without the assumption.
  - The solver proof at a free r* covers every value of r*.

The same applies along the symbolic row: positions l* with □Q(l* − 1) assumed and □Q(l*) asserted, with the base position 0 tied to the row stage of row i (`m5_in_v`, `m5_in_b`).

### 1.3 Ghost correspondence

| ghost of the full model (Stage 4.2/4.3) | sliced model | correspondence |
|---|---|---|
| `s42_cr[r]`, `s42_mr[r]` for all r (17 + RW + 1 bits each) | two ghost values only: `g_prev` (row r* − 1) and `g_cur` (row r*). `g_cur` is a register fed from `g_prev` on the enable of row r*'s half (the same update as `s42_cr[r*]`). `g_prev` is a free input, constrained only by the assumption □P(r* − 1) | by construction, `g_cur` equals the full ghost at r* whenever `g_prev` equals the full ghost at r* − 1. The assumption is exactly the statement proved for the full ghost at r* − 1 (I-r at index r* − 1, or I-0) |
| head ghosts `g_lk`, `g_off`, `h_last` | unchanged (established at 64x64 by `s42_m5h3`, T-b) | assumed (S42_M5H_A) |
| `s42_q[l]`, `s42_n` (symbolic row) | `q_prev` (free, assumed □Q(l* − 1)) and `q_cur` (register); `s42_n` at the symbolic column j = l* | as above |

**Design state is not sliced.** The engine's own registers (`xv`, `xk`, `xm` of every row, `v_h` / `f_h` of every cell) stay whole. P(r) reads the engine at rows r − 1 and r only. Equality at the selected index determines that index's transition, because the only cross-entry read (r − 1) is supplied by the assumption.

### 1.4 What each property covers

| obligation | P / Q content | where |
|---|---|---|
| product association | the token at a row carries its job's rows ghost (`m5_vm`); consecutive valid tokens of a job continue the index (`m5_ch_v`) | I-r on rows |
| initialization | a first token has index 1 (`m5_vf`); a cell's count restarts at `first` (`m5_q_f`, `m5_n`) | I-r, I-l |
| term count | count = index of the last term processed (`m5_n`) and ≤ 32,768 (`m5_cb`, `m5_qb`) | I-l at l* = j |
| stale and duplicate exclusion | a bubble carries the last index (`m5_ch_b`, `m5_q_b`); no index repeats or skips; a row outside the token's job does not take it (`m5_in_b` with `rc`) | I-r, I-l |
| reset | the ghosts reset with `rst_n`; the base index starts from the head's reset values | I-0 |
| abort | the head keeps running out the aborted block (E2 does not clear `hv` at an abort). The tokens are ordinary tokens with continuing indices; the next job's first term restarts the cell count | no special case: the properties hold through the run-out |
| accepted block transitions | SINGLE, FIRST, CONT and LAST launches (the head lemma: `g_off` continuation, `m5_end`, `m5_acct`, `m5_first`, `m5_first_k`), and a mode change (`mode_flush` resets the ghosts) | assumed head lemma (64x64 T-b) |
| composition with the W56 bound | premise B-4 (`m5_terms`) at the symbolic cell | I-l at l* = j |
| finalization equality | NOT here: it needs M8-L (docs/291) at 64x64, which is a separate plan item | — |

### 1.5 Validation before 64x64

The sliced construction is first run at 4x4 and 16x16. There the full proofs exist (`s42_m5c` PASS), so a sliced PASS at those sizes cross-checks the construction against an independent full proof. A control at 4x4 breaks P at r* (index off by one). It must fail on that line only.

### 1.6 Proposed allocation (MA-4 balance 602.9 s; not spent)

| check | depth | limit (s) |
|---|---|---|
| `s45_m5r_base0` / `_ind0` (I-0, rows 0 and H) at 4x4, 16x16, 64x64 | 4 / 2 | 10 + 10, 15 + 15, 30 + 40 |
| `s45_m5r_ind` (I-r, symbolic r*) at 4x4, 16x16, 64x64 (base + step) | 4 / 2 | 10 + 10, 15 + 20, 30 + 60 |
| `s45_m5l_ind` (I-l, symbolic l*, with the cell at j = l*) at 4x4, 16x16, 64x64 (base + step) | 4 / 2 | 10 + 10, 15 + 20, 30 + 60 |
| controls at 4x4 (r* off by one; l* off by one) | 14 | 10 + 10 |
| **total** | | **515** (from MA-4; no transfer) |

## 2. ILK-0, I-1 and I-2

### 2.1 Registration of ILK-0

- **ILK-0 is registered as a strengthening proposed after the earlier failure.** `s42_ilk_ind_4x4k4` and `s42_ilk_ind_16x16k128` FAILED (DUT_FAILURE at `s42_props.vh` lines 275 and 277: `ilk_stg1`, `ilk_hd1`), and `s42_ilk_ind_64x64k128` TIMED OUT. These records are retained unchanged.
- **ILK-0 is a separate reachability lemma, not an environment assumption** (docs/290 section 3). It is proved by itself, with base and step at each size, before any use.

**ILK-0 content.** Partition 1 holds work only in SPLIT:
- `pv[1] → mode`;
- `hv[1] → mode`;
- `sv[2] ∨ sv[3] → mode`.

**Why it may be true.**
- A start of partition 1 is accepted only in SPLIT.
- A mode change happens only at an acceptance with every product IDLE (`fl_mode`).

**The open question the proof decides.** Whether E2 can change the mode back to FULL while partition 1 still has a valid slot draining. If it can, ILK-0 is false, its base case fails, and the interlock completeness needs another formulation. That is a decision for the owner, not a further strengthening.

### 2.2 I-1 and I-2

| item | content | prerequisite |
|---|---|---|
| **I-1 interlock completeness** | `s42_ilk` lines, re-run as step checks with ILK-0 ASSUMED (`S44_ILK0_A`). The base cases are already PASS at three sizes, but they are re-run against the new model | ILK-0 established at the size |
| **I-2 local decode correctness** | one-step frame from a free state: a write at (ctx, row, seg) or (buffer, bank, ctx, k) changes only that entry and its block maximum. `ea_max`, `eb_max*` and `rra` / `rrb` flat; the deep buffers at a symbolic entry (each entry's next value depends only on the write port and on itself: E2 lines 124 to 164). Without the lifecycle list (a structural fact), like `S44_M6FS` | none |
| **L-1 loader legality** | NOT a PE proof. `wa_row` < R, destination ownership, context free: retained upstream guarantees (docs/288 section 2; aix-arch docs/152 E4-108) | integration (OB-8) |

### 2.3 Proposed allocations (not spent; the source to be named by the owner)

MA-8 is spent by the Stage 4.4 M-11 package, apart from a margin. The interlock was planned in MA-8, so this needs a new release: from the unreleased reserve (3,048.2 s) or from MA-2 (balance 325.1 s, the drain-lemma allocation). It is not a transfer by this document.

| check | sizes | limits (s) |
|---|---|---|
| ILK-0 base / step / cover / control | 4x4 | 10 / 10 / 10 / 10 |
| ILK-0 base / step | 16x16; 64x64 | 10 / 15; 20 / 40 |
| I-1 step (ILK-0 assumed), with base | 4x4; 16x16; 64x64 | 5 + 10; 10 + 15; 20 + 40 |
| I-2 frame step + control | 4x4 (control); 16x16; 64x64 | 10; 15; 30 |
| **total** | | **280** |

## 3. E4-102 safe-retirement verification (VR-1; plan, docs/293 section 3)

| check | content | sizes | limits (s) |
|---|---|---|---|
| VR-1 | while any row-chain stage or column-chain top holds a valid reference-using token of the aborted product's slot (the M8-L slot tags), `rpr` is set. That is: no residual reference read after the protection window | 4x4; 16x16 | 20 + 20; 30 + 40 |
| VR-1 control | `rpr` cleared one row early | 4x4 | 10 |
| **total** | | | **120** (MA-7 balance after Stage 4.4 is about 389 s, if the owner names it) |

VR-1 depends on M8-L, which is in this release, at the size.
