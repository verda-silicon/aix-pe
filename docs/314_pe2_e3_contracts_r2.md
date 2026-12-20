# 314. PE-2 E3 contracts, revision 2: D-K′ P1 reconciled with DKS-1 to DKS-7 (and its fit), D-CLEAN reconciled with CUD-1 to CUD-8 (with M2-A2), the E3 M-5 per-assertion decomposition, and the evidence-transfer update. PROPOSAL

> Status: **PROPOSED** (owner, docs/311 sections 1, 3, 4; aix-arch `docs/161` at `44a9dd77`). Supersedes docs/307 sections 3 and 5 and docs/309 section 2 where they differ; those stay as history.
> - **Documentation only for D-CLEAN and the E3 M-5 decomposition.** No E3 implementation exists or is authorized. E2 `b1e0f11` is immutable.
> - **P1 is NOT executed:** its revised obligations do not fit P1's released solver time with any margin, and the unit of its 3 elaborations is not defined consistently with this repository's practice (section 1.5). A specific amendment is requested.

## 1. D-K′ P1, reconciled with DKS-1 to DKS-7

### 1.1 The local predicate (DKS-3, DKS-4)

For a start of partition p presented with mode request `mode_req`, on the whole presented fields:

`shp_ok[p] = (1 ≤ k ≤ KMAX) ∧ (1 ≤ n ≤ C) ∧ (1 ≤ m ≤ M(p, mode_req))`, with **M(0, 0) = R** (FULL, or PART = 0), **M(0, 1) = H**, and **M(1, ·) = R − H** for partition 1 whatever `mode_req` (partition 1 is ready only with `mode_req = 1`; R-16 B1).

- **The mode compared is `mode_req`** (DKS-3 "the mode the job will execute in"): an accepted start sets `mode <= mode_req` (E2 lines 272, 278), and a start is ready only if `mode_req == mode` or the engine is idle (`mode_ok`, line 207). So the job runs in `mode_req`.
- **Partition 1's limit is R − H** (DKS-3). E2's partition 1 has the physical rows H .. R − 1, i.e. R − H rows; but E2's own COMMIT bound for partition 1 is `c_rows = H` (line 545), and NA-K's `a_shape1` bound is `R / 2` (`fc_top_p.sv` line 41). **For even R, R − H = H = R / 2 and all three agree. For odd R they do not:** R − H = H + 1, while COMMIT and NA-K use H. DKS-3 (R − H) and DKS-4 (exactly NA-K's predicate) then cannot both hold. **Resolution in the candidate:** the parameter domain of the D-K′ engine is restricted to even R when PART ≠ 0, checked at elaboration (`pe2/stage4.7/dk/mx_stream_pk.v`, `g_dk_param_check`), so the bound is written R − H and equals NA-K's R / 2. Every configuration used (4x4, 16x16, 64x64) is even. The odd-R question goes to the Architecture as AQ-3 (docs/315).
- **Commit-path check (DKS-3):** COMMIT bounds `cm` by the current mode's rows (`k_ok`, line 556: `cf_m ≤ c_rows`, `cf_n ≤ C`), and every mode change empties the configuration (`mode_flush`, line 573), so a reference-enabled start or product block (whose shape must equal the committed one, `cfg_s`, `assoc`) has a range-checked shape in its mode. **The check is applied at every start anyway** (preferred), so it does not depend on the commit path.
- **Representability:** R ≤ 2^(RW+1) − 1, C ≤ 2^(CW+1) − 1, KMAX ≤ 2^(KW+1) − 1, checked at elaboration (R-14 B2).

### 1.2 Refusal (DKS-1, DKS-5, DKS-6)

- A start with `shp_ok[p] = 0` presented to a ready partition is **refused** (`st_refused[p]`), atomically, the other partition unaffected; not a fault, no ERROR (docs/307 sections 3.2, 3.3).
- **An engine-local refusal is not an ISA fault and not an ISA zero-work outcome (DKS-5).** It introduces no zero-extent semantics. ISA E11 (an `MMA` with N = 0 is legal zero work) and E6 (K = 0 is `BAD_SHAPE`) are unchanged; how a zero extent is realized above the engine is the ISA's and the issuer's (C-ISS). A zero-extent start reaching the engine is an issuer non-conformance, observable only as a refusal.
- **IO-K stays open upstream (DKS-6, XOM-44).**

### 1.3 The obligations (DKS-2, DKS-4, DKS-7)

| # | obligation | form | sizes | assumes |
|---|---|---|---|---|
| **KL-0** | `shp_ok[p]` ≡ `a_shape_p` (the NA-K predicate of `fc_top_p.sv` lines 40-41) for every value of the presented fields, **in every combination in which partition p can be ready** (p = 0: both `mode_req` values when PART ≠ 0, `mode_req = 0` when PART = 0; p = 1: `mode_req = 1`, PART ≠ 0). Outside those combinations a start is neither accepted nor refused and neither predicate matters (R-16 B1) | combinational equality, one step, free inputs | 4x4, 16x16, 64x64 | nothing |
| **KL-1** | the intermediate against E2, cycle for cycle on every output, under the full NA-K | relational product machine (as `e2_pm1`), base and step, with the state correspondence | 4x4, 16x16, 64x64 | NA-K |
| **KL-2** | refusal and frame: for every value of the k, m and n fields (including values whose low token bits are legal, m in (H, R] for partition 0 in SPLIT, and 0), both partitions, both modes, all four positions, with and without references: a start presented to a ready partition with `shp_ok = 0` is refused, and the next state of **both** partitions equals that of the same cycle with `start[p] = 0`, except `st_refused[p]` | two-copy, one step from an equal free state | 4x4, 16x16, 64x64 | **nothing about the shape** |
| **KL-3** | XK-0 (every staged, head, row-chain, row-H and column-chain index inside the block) **and the partition row-index bounds** (`prow0 < M(0, mode)`, `H ≤ prow1 < R`, `dr[p] < sm` of the draining slot, `sm ≤ M(p, mode)` of every valid slot) without NA-K's shape bounds | the XK-0 models with `a_shape` removed (m, k, n free); base, step, the three separate covers; control: the same environment on E2 must fail | 4x4, 16x16, 64x64 | L-1a only |
| **KL-4** | the RF-2 isolation relation (the docs/306 decomposition, every component) without NA-K | two-copy, as R48-O | 4x4 | L-1a only |
| control KL-2c | KL-2's environment on E2 (no local check) must fail the frame property | two-copy | 4x4 | nothing |

Legal-shape identity (KL-1) and illegal-shape refusal (KL-2) are evidenced separately (KXI-6). E2 evidence with NA-K assumed stays valid and conditional on NA-K (DKS-7).

### 1.4 Solver estimate

| obligation | checks | estimated limit (s) |
|---|---|---|
| KL-0 | 3 sizes × 1 | 15 |
| KL-1 | 3 sizes × (base, step) | 450 (docs/309's estimate; the earlier 300 had no basis, R-16 B2) |
| KL-2 | 3 sizes × (base, step) + control | 110 |
| KL-3 | 3 sizes × (base, step, 3 covers) + control | 340 |
| KL-4 | 2 partitions × (2 controls + 12 components) | 235 |
| **total** | | **1,150** |

The estimate exceeds P1's 1,000 s, before any margin; it also depends on the R48-O and R48-X results of this round (docs/316), which are the E2 analogues of KL-4 and KL-3.

### 1.5 Fit: **does not fit; P1 stopped before execution**

**Solver time (the decisive ground):** the revised obligations need about 1,150 s against 1,000 s released (section 1.4), with no margin for the 64x64 checks.

**Elaborations (the unit is unclear, R-16 B2):** docs/309 described P1's 3 elaborations as "lint, two model builds", while this repository has never counted formal model builds against an elaboration budget (docs/312: model builds belong to the released solver checks; docs/309 lists no builds for P3 and P4). Under that practice 3 elaborations would cover the intermediate's lint per configuration, and the models below would belong to the solver checks. **If, instead, each formal model of the intermediate is one elaboration** (the reading docs/309's wording suggests), the revised obligations need:

| item | elaborations |
|---|---|
| lint and the parameter check, per configuration | 3 |
| KL-0 | 3 |
| KL-1 | 3 |
| KL-2 and its control | 3 + 1 |
| KL-3 (xk0, three single-cover models, per size; one control) | 12 + 1 |
| KL-4 (24 components + 4 controls) | 28 |
| **total** | **54** |

**P1 is not executed and no P1 file is built** (docs/311 section 3). **Amendment requested (AM-P1):**
- **define the elaboration unit** (lint per configuration only, or every formal model of the intermediate);
- and release one of: **(i)** P1 as specified, **1,150 solver-s** (plus the owner's margin), with 3 lint elaborations or 54 model elaborations according to the unit; or **(ii)** P1a first: lint, KL-0, KL-1, KL-2 with its control (575 s; 3 or 13 elaborations), then P1b: KL-3 and KL-4 (575 s; 0 or 41 more) after P1a passes and after the E2 R48-X and R48-O results are reviewed.
- The KL harnesses (top-level equality, two-copy refusal, product machine against E2, the XK-0 environment without `a_shape`) are written and reviewed with the amendment, before any build.

## 2. The E3 M-5 per-assertion decomposition (S47-3; for the eventual E3 proof, not run)

**Problem.** The Q-1 I-l step at 64x64 asserts eight lines L₁ … L₈ jointly (`s47_props.vh`, `m5q_inv` … `m5q_terms`) under the assumptions A (lifecycle list, head lemma, I-r at r*, the l* − 1 lines, the one-hot ties, NA-K). It timed out on E2 (`s47_m5q_ind_64x64k128`). The joint induction step at depth 2 is: A(0), A(1), L(0) ⊢ L(1), with L = L₁ ∧ … ∧ L₈.

**Decomposition into eight models M_k (k = 1 … 8):**
- M_k asserts L_k only.
- M_k assumes A, and for every j ≠ k the **one-cycle-delayed copy** of L_j: a ghost `h_j` with `h_j <= L_j` every clock (no reset) and the assumption `h_j`. **The assertion of L_k and the assumption of `h_j` use the same sampling form** (both clocked immediate statements in `always @(posedge clk)`, as every line of `s47_props.vh`), so erratum E-7 shifts both by the same one solver step (R-16 B3).
- **Solver-step table** (clocked statements at step s read the values of step s − 1; `h_j` at step s − 1 holds L_j of step s − 2):

  | solver step | L_k (asserted) reads | `h_j` assumption reads | meaning |
  |---|---|---|---|
  | 0 | free (no previous step) | free register | nothing constrained |
  | 1 | L_k(0) | `h_j`(0): free register | hypothesis L_k(0); **L_j(0) not yet constrained** |
  | 2 | L_k(1) | `h_j`(1) = L_j(0) | hypothesis L_k(1) and L_j(0) |
  | 3 | L_k(2) — **checked** | `h_j`(2) = L_j(1) | conclusion L_k(2) from L_k(1), L_j(1) |

  **So each M_k runs as induction depth 3**, not 2: at depth 2 the last step's `h_j` is the free initial register, and the hypothesis on L_j would be vacuous.
- A joint base (the 64x64 Q-1 base, PASS on E2, re-run on E3).

**Induction hypotheses, exactly:** in M_k's checked step, the hypotheses are L_k and every L_j (j ≠ k) **at the immediately preceding cycle**, plus A. The conclusion is L_k at the checked cycle. **No line is assumed at the cycle it is concluded at.**

**Well-founded order (with the index induction):** the l* − 1 lines (the predecessor position) are assumed **at the same cycle**. They are proved by the same model at position l* − 1, whose own predecessor is l* − 2, down to l* = 0, which assumes none. So each obligation L(t, l*) depends only on L(t − 1, ·) (through `h_j` and the induction hypothesis) and on L(t, l* − 1) (the predecessor lines): both strictly smaller in the lexicographic order (t, l*), which is well founded.

**Non-circular composition argument.** Let P(t) = L₁(t) ∧ … ∧ L₈(t).
- Base: P(0) … P(d − 1) by the joint bmc.
- Step: M_k proves, for every state sequence satisfying A, P(t − 1) ⇒ L_k(t). The conjunction over k gives P(t − 1) ⇒ P(t), which is exactly the joint step.
- By induction on t, P(t) holds for all t. Each M_k uses the other lines only at earlier cycles, so there is no assume-guarantee cycle at a single cycle. The `h_j` at step 0 is a free register (constrains nothing of the engine), so the decomposition adds no hypothesis the joint step lacks.

**Checks it needs before the 64x64 runs (on E3, reduced sizes first):**
- **D-1 correspondence:** at 4x4 and 16x16, all eight M_k PASS where the joint step passed (expected), and the joint step is reproduced.
- **D-2 alignment control:** a variant in which `h_j` is delayed by two cycles (the hypothesis about step −1 only) must fail on some L_k at 4x4 (the hypothesis at the immediately preceding cycle is needed: shows the delay is the intended one, not vacuous).
- **D-3 vacuity:** the Q-1 cover (`c_m5q`) at 4x4 with all `h_j` assumptions present (no contradiction introduced).
- **D-4 circularity canary:** a model with a deliberately false line L_f (the off-by-one `[p_canary47]`) asserted and every `h_j` (j ≠ f) assumed must still fail at 4x4; if the `h_j` assumptions made a false line provable, the composition would be circular.
- Then the eight 64x64 steps, each its own obligation; a failure of one is preserved and diagnosed, the others still count only jointly (M-5 needs all eight and the base).

## 3. D-CLEAN, reconciled with CUD-1 to CUD-8 (documentation only)

### 3.1 The stall input (STL-2): S-1 selected in direction

- **S-1:** `stall[p]` is an **operand-availability or loader hold** for partition p, owned by the future **C-LDR** integration contract (`docs/161` section 8). **No driver implementation exists and no service bound is established.**
- Under S-1, DO-A and DO-F make cleanup independent of `stall[p]`; normal-output finality depends on it as a computation precondition only (PR-3, p-enabled cycles), which needs no service guarantee. **G-A and G-F are not used** (CUD-8).
- The SQR route of docs/307 section 5.2 is **withdrawn**: it advanced frozen work through the array and its bound counted `enq[p]` cycles, which CUD-1 and CUD-2 reject.

### 3.2 D-A: decoupled invalidation and discard (DO-A; a named part of D-CLEAN)

**Two regimes, chosen per cycle:**
- **Regime N (no stall during cleanup):** while p has squashed work and `stall[p] = 0`, the engine behaves exactly as E3 without D-A (E2 plus D-K′ and D-HS): squashed rows drain through `want & sqd` on that timing. This keeps cycle identity with ENG-R on every sequence in which `stall[p]` is not asserted between the abort and its completion (CUD-3). **Dependency (R-16 B7):** that a `conflict[p]` of squashed-only work is released by a squashed discard rests on M8-T-class wavefront ordering (`m8t_ts`, `m8t_x`), not yet established (RF-1).
- **Regime F (flush), entered in the first cycle in which p has squashed work and `stall[p] = 1`, and kept until cleanup is complete:**
  1. **invalidate only the aborted work's in-flight terms, without array progress** (R-16 B4: new work accepted after the abort may already have launched into a freed slot, and must not be touched). Let S be p's squashed slot whose rows are not all final, and `sel[S]` its finality frontier. S's remaining terms are only in rows above `sel[S]` (rows up to `sel[S]` are final, so their terms have passed); a newer, live job's wavefront is at or above `sel[S]` from below (`m8t_ts`: its first term has passed no row beyond `sel[S]`). D-A clears the row-chain stage valid bits and (step 2) the cell pipelines **of p's rows above `sel[S]` only**. The head (`hv[p]`) and p's column-chain stage valid bits are cleared **only if the newest launched job of p is squashed** (then they carry only aborted terms); otherwise they belong to the live job and are kept;
  2. **clear those rows' cell pipelines** through the cells' reset input, driven by a registered per-row clear (`mx_cell` unchanged; only its reset connection is gated);
  3. **discard:** retire each squashed slot of p, one per cycle (its rows' ownership released, `abt_done[p]` pulsed once per slot, its `dr` reset), the draining slot first;
  4. HS_p is already empty (cleared at the abort, BRA-12);
  5. a live job staged or launched after the abort is untouched; its launch and progress remain gated by `stall[p]` as normal work (PR-3).
- The abort itself is unchanged: an acceptance in the abort cycle stands; an unaccepted offer is withdrawn; the staged job is dropped; both slots are squashed.

### 3.3 DA-1 to DA-5, stated separately

| # | obligation (CUD-2) | how D-A meets it | evidence (CUD-4) |
|---|---|---|---|
| **DA-1** bound | cleanup complete (every `abt_done`, every **aborted** slot retired, its ownership released, HS_p empty, AM-31 protection released, and p idle **unless new work has been accepted after the abort**, in which case "no aborted work remains" is the end point; CUD-1 says "p idle", so this reading goes to the Architecture as AQ-7) within **B_A** engine-enabled cycles of the accepted abort | regime N: E2's run-out, bounded by the M8-A ranks of p's two slots at the abort, R₁ + R₂ with R = `scd + (sm − dr) + (sm − 1 − sel)` ≤ (KMAX + C − 1) + 2·M(p); every `conflict[p]` cycle of squashed-only work discards a row (no consumer). Regime F: 3 cycles from its entry. **B_A = 2·(KMAX + C − 1 + 2·M(p)) + 3** (a valid upper bound only if every cycle lowers the rank; to be proved by M8-A), a formula in the engine parameters (in-flight work at most two slots) | M8-A restated on E3 in engine-enabled cycles from the abort, `stall[p]` free and **not assumed released**; a cover with `stall[p]` held through the whole cleanup; **a control: the restated property on E2 must fail** (documents PLS-4's gap) |
| **DA-2** independence | for every behaviour of `stall[p]`, `stall[q]`, either partition's `conflict`, both consumers and q's activity; SBD-4 only | regime F reads none of them; regime N needs no consumer (squashed discard) and is left the moment `stall[p]` asserts; `conflict[p]` of squashed-only work is released by a squashed discard in the same or next cycle (to be proved, not assumed); q is never read | the same M8-A with all of them free |
| **DA-3** nothing offered | no squashed row converted, captured or offered; an unaccepted offer withdrawn in the abort cycle; an accepted row stands | `want_n = want & ~sqd` (unchanged); HS_p cleared at the abort; precedence acceptance > abort clear (D-HS) | X-5 (D-HS) and a DA-3 line: `sq` of the draining slot ⇒ `!out_valid[p]` |
| **DA-4** no stale effect | no term of the aborted work writes an accumulator row later work of p owns; no aborted work reads p's references after their protection ends | regime N: rows are discarded only after their terms have passed (E2 timing); regime F: no term survives (steps 1, 2). The references are protected (`rpr`) until the squashed product slot retires (AM-31), after which no aborted token exists in either regime | a ghost "term of aborted work in row i" with the line: it never coexists with `own[i]` of later work; and the AM-31 line restated |
| **DA-5** q unaffected | E4-67 | regime F touches only p's rows, chains and slots; in FULL partition 1 holds no work (ILK-0) | M-11 relation with D-A in P's state |

**Reset-domain note:** step 2 gates the cells' asynchronous reset by a registered signal. That needs a reset-domain review before implementation; the alternative (a synchronous clear inside `mx_cell`) would change `mx_cell`, which the contract keeps unchanged.

### 3.4 DO-F: DF-1, decoupled discard (CUD-5, CUD-6)

- **Starting point:** the cleanup request, i.e. the cycle in which an acknowledgment is accepted while the error is held (E4-91). A cleanup by abort is §3.2; by reset, E4-63. **The PLS-5 (A) phrase "from the point at which the older rows are offerable" is not used (CUD-7).**
- **(F-c) Discard of the faulted work, DF-1:** in the cleanup-request cycle, the faulted product's slot is squashed and **retired without waiting behind older work**:
  - if it is p's draining slot (no older work): regime F of §3.2, entered at once;
  - if an older, non-faulted slot D is draining: the faulted slot O is the newer one. Its terms are in rows below D's drain pointer only (O owns only rows D has drained, `m8t_x`), and D's final rows are protected by ownership. D-F invalidates the head (O's), the column-chain stage valids (O's: D's terms have all passed the top, D's row 0 being final), the row-chain stage valids and the cell pipelines **of the rows below `dr[p]`** (O's rows), releases their ownership, clears `sv[O]` and sets `wsl[p]` to O (the two-slot ring stays ordered: D is still the oldest).
  - The faulted product's ERROR is released and its record cleared (E4-64) at that retirement.
  - **Bound B_F = 3 engine-enabled cycles** from the request (2 when an older slot drains; 3 when the faulted slot is the draining slot, as regime F), regardless of `stall[p]`, the consumers, `conflict` and q; SBD-4 only (R-16 B8).
  - **Order of indications:** the faulted product's retirement (ERROR released) occurs before the older slot's `done`; the faulted product has no accepted row. Whether that out-of-order completion is acceptable under E4-64 / BRA-10 is AQ-6.
- **(F-a) Older rows becoming final:** D's rows, a computation property in p-enabled cycles (PR-3). **Never part of the cleanup bound.**
- **(F-b) Their acceptance:** normal output (E4-107 (1), PR-1), engine-enabled, conditional on p's consumer only.
- **Evidence:** (F-c) as DA-1 for the faulted slot, from the request, `stall[p]` free; (F-a) and (F-b) by M8-L and PR-1, separately; a cover with an older slot draining under `stall[p]` while the faulted slot is discarded.
- **M-2:** product sequences are outside M-2's domain (single jobs, `pos = 0`, `ack = 0`), so DF-1 needs no M-2 amendment. A standalone SINGLE's failed launch drops the job with nothing in flight (E4-92), unchanged.

### 3.5 Where a timing change is unavoidable

- Regime F changes timing relative to ENG-R exactly on single-job sequences in which `stall[p]` is asserted while p has squashed work: `abt_done[p]`, `ready[p]`, `busy[p]`, p's `a_use` / `b_use`, and what follows causally from p's earlier idleness. **Any DO-A design must differ there**: ENG-R's run-out waits for `stall[p]`, and DA-2 forbids waiting.
- Regime N is cycle-identical everywhere else (CUD-3).

### 3.6 M2-A2 (proposed text, narrowly scoped; for the owner and a non-author review)

> **M2-A2.** On a single-job input sequence (legal shapes, products tied off) in which `stall[p]` is asserted in some cycle between an accepted abort of p and p's abort-cleanup completion on ENG-R, the cycle-for-cycle comparison of M-2 is replaced, **for partition p's abort cleanup only**, by:
> - (a) **prefix identity:** every M2-C output equal cycle for cycle before the first cycle c₀ in which `stall[p]` is asserted while p has squashed work;
> - (b) **causal confinement:** from c₀, timing may differ only for: `abt_done[p]`; the retirement of p's squashed slots and the release of their row ownership; p's `ready`, `busy`, `a_use`, `b_use`; **`out_data` / `out1_data` in cycles in which p does not offer a row** (the converter shows the accumulators of the selected row, which regime F has cleared and ENG-R has not; R-16 B5); the acceptance cycle of p's later starts; the presentation and acceptance cycle of a later **mode-changing start of either partition**, which is presented only in an all-idle cycle (docs/313 (d-4)); and the same chain for p's later work, compared under (c);
> - (c) **re-alignment:** the correspondence R is taken **modulo the accumulator contents of rows no slot owns**; from the cycle both runs have completed p's cleanup, the states are R-related up to a time shift; p's later execution is cycle-identical up to that shift under a time-invariant environment (as docs/313 section 5), with the input relation of docs/313 (d);
> - (d) **never relaxed (CLR-5):** the same rows of p accepted before the abort, **none after it**, **one `abt_done` per aborted job**, the same refusals and configuration states in order, every result word of an offered row equal; **q's outputs cycle-identical throughout, except the presentation and acceptance cycle of a mode-changing start of q and what follows from it** (R-16 B6).
>
> Not amended: every sequence without `stall[p]` asserted during p's cleanup (CUD-3); FULL and SPLIT otherwise; M2-A1; M-2's status. It does not close M-2.

## 4. Evidence-transfer matrix, updated (supersedes the changed rows of docs/309 section 2)

| criterion | change since docs/309 | E3 class and obligation |
|---|---|---|
| **M-2** | M2-A1 r2 (docs/313); M2-A2 (§3.6) | **X**: X-6 from any R-related state under no `fin` contention, X-6a, X-7 (after M2-A1), X-7f (FULL after a mode change); **X-A2** for regime F (after M2-A2) |
| **M-5** | S47-1: Q-1 4x4 / 16x16 accepted, 64x64 base-only | **R**: I-r, I-l by the §2 decomposition at 64x64 (D-1 to D-3 first); finalization after M8-L |
| **M-8** | RF-1b run on E2 (step DUT_FAILURE on `m8t_pnew`); **M8-L and M8-A NOT_RUN**; **[Corrected in Stage 4.9 (docs/320): the docs/316 ledger controls]** | **R** M8-T with the shape lines (they hold without NA-K by D-K′), M8-L; **S**: M8-A restated in engine-enabled cycles from the abort, `stall[p]` free, with the E2 control (CUD-4); **N**: DF-1 (F-c) from the request; (F-a), (F-b) separately |
| **M-11** | RF-2 decomposition run on E2 (`en0` PASS, 4 controls found, 23 TIMEOUT); E2 RF-2 execution stopped (S48-3); **[Corrected in Stage 4.9 (docs/320): the docs/316 ledger controls]** | **R** with HS_p and the D-A / D-F state in P's state; **N**: KL-4 |
| **XK-0** | the 16x16 separate covers run on E2 (one reached, two TIMEOUT); **64x64 NOT_RUN**; carried into KL-3 (S48-4); **[Corrected in Stage 4.9 (docs/320): the docs/316 ledger controls]** | **N**: KL-3 including the partition row-index bounds |
| **D-K′** | KL-0 added; R − H; P1 stopped (§1.5) | **N**: KL-0 to KL-4, KL-2c |
| **D-CLEAN** | SQR withdrawn; D-A regimes N / F; DF-1 | **N**: DA-1 to DA-5 evidence (§3.3), (F-a) / (F-b) / (F-c) (§3.4), the regime-N identity (CUD-3), X-A2 |
| **I-2** | I-2C2 run on E2: TIMEOUT; steps NOT_RUN; no fourth control (S48-4); **[Corrected in Stage 4.9 (docs/320): the docs/316 ledger controls]** | **R** after it is established on E2 |
| every other row | unchanged from docs/309 | as docs/309 |

**Local shape-check evidence (KL-0 to KL-4) versus upstream obligations:** unchanged from docs/309 — IO-K (XOM-44, C-ISS) and the loader (XOM-35, C-LDR, L-1a) stay open and are not discharged.

**Budget (docs/309 section 4), revised:** P1 per §1.5 (amendment AM-P1); P5 (D-CLEAN) rises by the DA / DF evidence (estimate +300 s, 12 elaborations); everything else unchanged. **Nothing beyond P1 is requested in this round.**

## 5. Non-author review R-16 (of sections 1 to 3)

| # | finding | class | disposition |
|---|---|---|---|
| B1 | KL-0 had an undefined case (M(1, 0); PART = 0 with `mode_req = 1`) | NB | M(1, ·) = R − H; KL-0 over the combinations in which p can be ready |
| B2 | the elaboration count (54) conflicts with the repository's own convention; KL-1's limit cut without basis | **BLOCKING** | **fixed:** §1.5 now rests on the solver estimate (1,150 > 1,000 s) and asks the owner to define the elaboration unit; KL-1 back to 450 s. The P1 stop stands |
| B3 | the §2 alignment under E-7: with both statements clocked, depth 2 leaves the hypothesis vacuous; an unclocked assumption would be circular | **BLOCKING** | **fixed:** same sampling form required, solver-step table, depth 3, D-4 circularity canary, well-founded order (t, l*) |
| B4 | regime F could destroy new live work launched after the abort; "p idle" may never be reached | **BLOCKING** | **fixed:** regime F flushes only the aborted work (rows above the squashed slot's finality frontier; head and column chain only if the newest job is squashed); end point "no aborted work remains" when new work exists (AQ-7) |
| B5 | stale `out_data` on non-valid cycles differs after regime F; R not preserved | **BLOCKING** | **fixed:** listed in M2-A2 (b); R modulo unowned rows' accumulators in M2-A2 (c) |
| B6 | M2-A2 admitted q's mode-start acceptance in (b) but required q cycle-identical in (d) | **BLOCKING** | **fixed:** (d) excepts exactly the mode-changing start of q and what follows |
| B7 | regime N's conflict release rests on unestablished M8-T ordering; "as E2" should be "as E3 without D-A"; B_A needs the rank argument | NB | recorded in §3.2, §3.3 |
| B8 | B_F = 2 conflicted with regime F's 3 cycles; the order of the faulted retirement before the older `done` unstated | NB | B_F = 3; order stated; AQ-6 |

After the fixes no blocking finding remains open. Everything here stays a proposal.
