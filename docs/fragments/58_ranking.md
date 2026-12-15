**Reading of the ranking (AC-55).**

- **No candidate policy improves on static scheduling (unlimited refill-ahead, eager drain) by more than the model's error, in the model or in the
  RTL, on either set.** The drain policies (lazy, batched) are within about 0.1 % of eager on a steady interface and are indistinguishable from it and from
  each other; on the gated interface they are equal or worse (up to +2 % on the population, more on single workloads).
- **Limiting the refill-ahead depth costs cycles, monotonically**: depth 1 costs 18 % to 20 % on a steady interface and 39 % to 44 % on the gated one;
  depth 2 costs 7 % and 12 % to 18 %; depth 4 costs nothing on a steady interface and about 1 % on the gated one. Double buffering (depth 2) is therefore
  NOT enough for these workloads: a tile needs two blocks, so depth 2 is a single buffer per operand kind. This is the same result as XB2 on set K
  (docs/57 section 7) and is confirmed by the RTL on both sets.
- **Model and RTL agree on the direction of every decided pair on H2** (0 of 952 pairs differ; 517 are undecided in both). On DV 28 of 1,176 pairs differ:
  13 on the steady interface, all with differences of about half a percent in the model and zero in the RTL (below the P95 of the model error), and 15 on
  the gated interface, where the largest are the cliff of limit L3 (one split workload).
- **Nothing is selected.** The outcome of XB7 is a negative one: among eight candidate policies the reference behaviour is not beaten, and the only
  sensitive parameter is the refill-ahead depth, which should not be limited below four blocks. The shortlist for stage f (XF2) is therefore: static
  scheduling, and refill-ahead 4 as the bounded variant if a bound on staged-but-unread blocks is wanted for other reasons (ownership table size,
  docs/61).
