- **Regression on the candidate RTL.** Every group of docs/67, docs/71 and docs/74 was run again as a recorded run on the candidate files; the table above
  says for each group whether the files it read are the files of this commit. The registered-mode proofs that stage e had left on earlier files (limit 8 of
  docs/74) are thereby on the candidate.
- **The three two-port checks of stage d that timed out (bounds 16 and 18) were not run.** They remain closure obligations.
  **Decomposition attempt (contingency line, justification: docs/76 section 6 asks for it where practical):** piece (i), "every request the guard is given is
  authorized on the state of its cycle", exists (the table's T4 and the front's wiring; with the boundary, FB1). Piece (ii), "a bank access for port p at an
  address belongs to an accepted, unfinished request of p that covers it", does NOT exist from stage a: its inductive invariant (`l1_rt2_ind`) is the data
  round trip of ONE port. A direct attempt at the write half of (ii) on the L1 alone with two ports (`decomp_l1_write_ownership_k1`, `_k6`): bounded to 12
  cycles it holds; by plain induction with k = 1 and k = 6 it is **NOT ESTABLISHED** (induction counterexamples from unreachable states of the channels;
  about 3 minutes each, no timeout). What it needs is the two-port generalization of stage a's strengthening invariant of the write channel and the
  interconnect; that is the remaining work, and it is its own package. Piece (iii), the agreement between the table's outstanding counts and the L1's
  (assumption E-b, the read-end tracker), is unchanged and open.
- **Contingency used:** the two recorded and the development invocations of that attempt, 0.2 h of 4 h.
