**Reading Study A (hypotheses of docs/119).**
- **HA-1 fidelity: confirmed on the third attempt.** The two failures were a crash of the operand generator and a check that generated "negative zero"
  inputs a signed integer cannot express; no non-zero value ever mismatched (section 1). What the agreement means: A's single-block arithmetic is the
  imported reference model's, which the engine RTL was checked against upstream: COMPONENT-CORRELATED. B agrees with the reference model's window
  function at (56, kmax 32768) and with a transcription of the cell at W = 56: SOFTWARE agreement only.
- **HA-2 single jobs: confirmed in software** (0 of 48,000). This is NOT the RTL compatibility result (ENG-C1 / ENG-V1 stay open).
- **HA-3 partition invariance: confirmed for B** (0 of 16,608). A changes on 60 to 96 % of the elements of the ordinary distributions when the block
  size or the block boundaries change, as its contract says it may.
- **HA-4 realistic stand-ins: confirmed.** B: 99.2 to 100 % correctly rounded, p99 at most 0.50 ulp, maximum 0.5001 ulp, at every K. A: 9 to 44 %
  correctly rounded, falling with the number of blocks; median up to 3 ulp, p99 18 to 387 ulp, maximum 1,664 ulp. A's errors are small in absolute terms
  (at most 6e-8 of the sum of magnitudes) but they are not "last-bit" differences once there are tens of blocks.
- **HA-5 stress classes: confirmed, with one correction.** `sbx30` (cancellation across blocks): A loses the whole result (median relative error 1.0),
  B keeps it to about 0.3 to 0.9 %. `quiet44`: B returns ZERO on every element; A's median relative error is 0.6 to 3.5 %. `quiet30`: B's median
  relative error 0.3 % against A's 2e-5 to 1.5e-4 (predicted "no large difference": WRONG; B is 20 to 130 times worse). `sbin30`: B is 1.5 to 4 times
  worse than A (predicted equal: the product-wide maximum is one binade above most blocks' maxima in a fifth of the rows). `sbin44`, `sbx44`: both
  return zero, identically. Truncation starts 24 binades below the largest product (S), not 40: a result that far below the cancelling terms is degraded
  under EITHER architecture.
- **HA-6 reference bounds: confirmed on the stand-ins, and quantified elsewhere.** On `gauss` and `relu` a row reference 1, 2 or 4 bits too high changes
  nothing measurable and 8 bits moves the maximum from 0.500 to 0.514 ulp; one bound for the whole tensor changes nothing. On `wide`, `blockscale`,
  `cancel` each bit costs about a factor of two: +1 bit keeps the maximum near 1 ulp (3 on `cancel`), +2 bits 0.5 to 11 ulp, +4 bits 0.8 to 128 ulp,
  +8 bits 7 to 9,220 ulp; A's p99 (20 to 130,000 ulp) remains above B's at +4 bits on every one of them, and above B's at
  +8 bits except on `blockscale` at K = 4096 (B 52 against A 26). A tensor-wide bound costs up to 11 ulp (`cancel`, K = 32768) and 5.9 ulp (`blockscale`).
- **HA-7 width and fraction bits: confirmed.** W = 48 with the growth-bound S is indistinguishable on `gauss` but falls to 44 to 78 % correctly rounded
  on `blockscale` and 74 to 96 % on `wide` (maximum up to 262 ulp), and static S = 16 changes single-job results (`wide`, K = 128: 73.9 % correctly
  rounded, maximum 78 ulp). (64, S above 24) changes nothing on the stand-ins, removes the residual errors on `blockscale`, and reduces B's error on
  `sbx30` by three to four orders of magnitude: more fraction bits are what the cancellation classes respond to.
- **HA-8 exact zeros: confirmed** for both.
- **HA-9 special values: confirmed for NaN and infinities (identical outcomes, 0 mismatches); the overflow case is NOT as predicted.** Products of 2^200
  that cancel exactly across blocks: A returns a non-finite result on every element (inf - inf); B returns a finite result, but it is ZERO, not the
  exact sum: the remaining terms are far below B's window. B is finite and wrong by the size of the small terms; A is non-finite. Sums that genuinely
  overflow: both infinity. Results near the subnormal range: B correctly rounded on all, A on 8 to 43 %. A reference one too low is flagged on every
  affected element; unflagged, the result would be garbage (the offending terms are dropped).

**Limits of Study A.** Synthetic operands only: the "realistic" stand-ins are distributions, not tensors of a model. One seed. Per-element model (one
row, one column): the references of a real tile are shared across a row of outputs, which this construction does not correlate. Sample counts of 128
at the longest products bound the observable tail at about 1 %. The study measures the two SEMANTICS; it says nothing about RTL.
