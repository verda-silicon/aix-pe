# 301. PE-2 M-5 I-l at 64x64: single-selection and registered-row reformulation, its exact correspondence and its plan. PLAN, not executed

> Status: **PLAN submitted before execution** (owner, docs/299 section 4, S45-5). Nothing in this document is built or run. No larger-limit rerun of `s45_m5l_base_64x64k128` (TIMEOUT 30 s, preserved) is proposed.
> - E2 `b1e0f11` unchanged.
> - The model it reformulates: S45_M5L, `formal/pe2_s45/s45_props.vh` lines 197-244 (docs/296 section 4).

## 1. What times out, and the hypothesis

The I-l properties (`m5l_inv` … `m5l_terms`) are stated at the symbolic row i = r* (`anyconst`, 7 bits at 64x64) and at the symbolic position l* (`anyconst`, 7 bits). Each cycle they read **five dynamically indexed bits of packed R·(C+1)-bit vectors**:
- `s45_vh[s45_r*(C+1) + s45_l]` and `s45_fh[…]`, the inputs of cell (i, l*);
- the same two at l* − 1;
- `s45_fh[s45_r*(C+1)]`, plus `s45_av[s45_r]` and the R-way reads of I-r.

At 64x64 each read is a 4,160-to-1 selection by an address computed with a multiplication and an addition.

**Hypothesis H-L (not verified; docs/298 section 4):**
- the base case spends its time in these five independent selections and the address arithmetic;
- the row chain itself is not the cause: I-r, which reads only R-way vectors, passed at 64x64 in 4.8 / 7.1 s.

## 2. The two reformulations, exactly

Both leave **every I-l property line unchanged as a statement**: the same ghosts `s45_qp`, `s45_qc`, `s45_n`, the same update rule and the same assumptions. They change only how the five cell-input bits are obtained.

### 2.1 Q-1: single selection, combinational (no change of timing)

New ghost wires, under a new define (`S47_M5Q`, proposed name):
- **one-hot row select:** `ro[R-1:0]`, an `anyconst` with `assume ($onehot(ro) && ro[s45_r])`. The binary r* stays the primary symbol of I-r, and `ro` is tied to it.
- **one-hot position selects:**
  - `lo[C:0]`, an `anyconst` with `assume ($onehot(lo) && lo[s45_l])`;
  - `lo1 = lo >> 1` (l* − 1), meaningful for l* ≥ 1.
- **the symbolic row, selected once per cycle:**
  - `vrow[C:0] = |{ro[g] ? {v_h[g][C], …, v_h[g][0]} : 0}` over g;
  - `frow` likewise for `f_h`;
  - `avr = |(ro & rv)`.
- **the cell bits:**
  - `vl = |(lo & vrow)` and `fl = |(lo & frow)`;
  - `vl1 = |(lo1 & vrow)` and `fl1 = |(lo1 & frow)`;
  - `f0 = frow[0]`.

The I-l lines then read `vl`, `fl`, `vl1`, `fl1`, `f0` and `avr` in place of `s45_vl`, `s45_fl`, `s45_vl1`, `s45_fl1`, `s45_f0i` and `s45_avi`, everywhere, including the ghost update.

**Structural correspondence CR-1** (every cycle, no temporal content):
- `vl == s45_vl`, `fl == s45_fl`;
- `l* = 0 || (vl1 == s45_vl1 && fl1 == s45_fl1)`;
- `f0 == s45_f0i`, `avr == s45_avi`.

Argument by construction: with `ro` and `lo` one-hot at r* and l*, each AND-OR selects exactly the bit the dynamic read selects. **CR-1 is to be checked**, not assumed, by an equality model (as S45_M5X) at 4x4 and 16x16.

**Temporal correspondence:** none. The selection is combinational in the same cycle, so every property holds at the cycle it held before.

**Reset:** unchanged. No register is added; `ro` and `lo` are constants.

**Index proof:** unchanged. It is the induction over l* of docs/296 section 4.3, with the predecessor assumptions at l* − 1 read through `vl1` and `fl1`. The well-founded base l* = 0 is the line `s45_l == 0`. The `lo1` selection at l* = 0 is the zero vector, and every l* − 1 line is guarded by `s45_l != 0`, as now.

### 2.2 Q-2: registered row (one extra cycle; used only if Q-1 does not complete)

Beside Q-1, the selected row vectors are latched:
- `vrow_q <= vrow`, `frow_q <= frow`, `avr_q <= avr`, every clock;
- **no reset** on these latches;
- a guard bit `g_q <= rst_n`.

The I-l lines are evaluated **one cycle later**, against the latched values and against latched copies of the ghosts they read (`qp_q`, `qc_q`, `n_q`, `c0_q`, `v0_q`, `rci_q`, `en_q`).

**Extra-cycle effect (exact):**
- the assertion evaluated at cycle t + 1 is the I-l statement of cycle t, guarded by `g_q` = `rst_n` at t;
- every statement of cycle t with `rst_n` at t is checked at t + 1, **including when `rst_n` is low at t + 1**: the latches are not reset, so a reset at t + 1 does not hide cycle t;
- the last cycle of a bounded run has no t + 1, so **the base depth is the Q-1 depth + 1** (erratum E-7 accounting);
- **the induction depth is 3** where Q-1 uses 2. From a free state the latches hold arbitrary values in the first step, so one more step is needed to make them copies of the engine.

**Reset (exact):**
- the async reset of E2 and of the I-l ghosts is unchanged;
- the latches sample the reset-cleared values when `rst_n` is low, and `g_q = 0` then suppresses the check of that cycle;
- this is the same as the unregistered property, which is guarded by `rst_n`.

**Structural and temporal correspondence CR-2:** `vrow_q(t+1) = vrow(t)` and `g_q(t+1) = rst_n(t)`, and likewise for the ghost copies. Together with CR-1 this gives: the latched check at t + 1 ⇔ the original check at t. **CR-2 is to be checked** at 4x4 and 16x16, by assertions over `$past`, beside the CR-1 equalities.

**Why Q-2 might help:**
- the selection at cycle t and the properties' use of it are separated by a register boundary;
- in the step, the solver relates two copies instead of re-deriving the selection.

This is a hypothesis as well. **Q-2 is proposed only as the fallback**, under its own names, if Q-1 times out.

## 3. SPLIT boundary at row H, and the I-r premise

Both reformulations select from the physical row r*. The row-to-partition map (`s45_lr`, `s45_rci`, `s45_en = en[r* ≥ H]`) is unchanged, so row H in SPLIT is handled as in S45_M5L. The I-r lines at the row are assumed as in docs/296, and I-r is established at 64x64.

## 4. Proposed checks (NOT authorized; names reserved, prefix `s47_m5q`)

| step | sizes | checks | proposed limits (s) |
|---|---|---|---|
| 1. correspondence CR-1 (Q-1) | 4x4, 16x16 | base, step | 5 + 5, 10 + 15 |
| 2. Q-1 I-l at the reduced sizes, to confirm the statement is unchanged | 4x4, 16x16 | base, step; the cover `c_m5l`; the off-by-one control `[p_canary]` at 4x4 | 5 + 5 + 20 + 10, 10 + 15 |
| 3. Q-1 at 64x64 | 64x64 | base, step | 30 + 60 |
| 4. only if step 3's base or step TIMES OUT: Q-2 | 4x4, 16x16 (CR-1 + CR-2), then 64x64 | base, step at each | 5 + 5, 10 + 15, 30 + 60 |

- **Total:** 190 s for steps 1 to 3; 125 s more for step 4.
- Every 64x64 check needs every reduced-size check and control of its variant.
- A timed-out name is never reused.
- **Finalization equality remains separate and depends on M8-L** (RF-1, docs/299 section 2).

## 5. Not done

No property file, model or check of this plan exists yet. Writing the `S47_M5Q` text, its non-author review, the preregistration and the budget are for the owner's next decision.
