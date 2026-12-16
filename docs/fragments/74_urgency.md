**Result: negative. Retirement-aware urgency shows no benefit, and it is not adopted.** Nothing is selected as a default; round robin remains the reference.

- **The candidate changes nothing measurable**: total cycles, every wait counter, the retirement time and the reuse delay are identical to round robin in all 8
  runs. The reason is in the last table: an entry is RETIRING for 614 cycles in all, summed over 8 runs of 9,500 to 48,500 cycles, and that is the UPPER bound
  of the cycles in which a hint could be set (how often it actually was set was not counted). With registered control operations a RELEASE is answered two
  cycles after its acceptance and the retirement is over by then: 0 ACQUIRE retries under every policy. Retirement does not wait on bank arbitration in these
  workloads, so there is nothing for an arbitration hint to speed up. The benefit docs/68 hoped for does not exist with arena-granularity regions and the
  planner's residency order; it might with long drains across a slow external link and a reuse-heavy plan, which was not constructed here.
- **Inverted hints are also identical to round robin**: nearly always both ports are "urgent", and R4 with every client urgent is round robin (the arbiter's
  own statement, `rtl/l1/l1_arb4.v`). Random hints move the total by -0.15 % to +0.01 %.
- **Static levels (the PE first) are worse than round robin** on the symmetric workload: +1.2 % steady and +11.6 % under the gated interface. The PE's bank
  waits fall from 16,756 to 196 cycles, but the system port's refills wait behind it, operands arrive later, and the matrix waits 40 % longer for operands.
  On the three other workloads the policies do not differ. Static priority for the PE is therefore not a free improvement either.
- **Wrong hints break nothing** (AC-67): the 16 runs with inverted and random hints pass every content check of the L0 and the L1, every drained byte and
  every protocol monitor, with the same ownership statistics. Structurally the hint is a function of the table's registers that nothing in the table, the
  front, the guards or a controller reads; it reaches only the level inputs of the bank arbiters, through one register per port. Formally (FE5, section 6):
  the bounded composition of the table with the two-port L1 on single-port banks under R4, with the level of every channel FREE in every cycle.
- **Waiting bounds per policy** (AC-68):

  | arbiter | bound | status |
  |---|---|---|
  | the control arbiter of the table (one operation per cycle in the whole L1, round robin) | a port that keeps its operation offered and stays open waits at most NP - 1 cycles | INDUCTIVE at 2, 3 and 4 ports, in both control modes (FE1, section 6); the seeded bug (pointer never moves) refuted |
  | bank arbiter, round robin (`L1POL = 1`) | NC - 1 grants of the bank | proved in PE-1.4 (`formal/pe1_4.py`, `rtl/memory/l0_rarb.v`); the file is unchanged since the tag `pe1_4-closure`; not run again |
  | bank arbiter R4 with any levels, static or hinted (`L1POL = 4`) | a channel that asks and is urgent: NC - 1 cycles from becoming urgent. **A channel that is not urgent has NO bound while urgent channels keep asking** | proved in the PE-1.4 closure with the levels free in every cycle, and the starvation counterexample recorded there (`formal/pe1_4c.py`: `arb4_urgent_wait_*`, the expected failure with `FNU`); `rtl/l1/l1_arb4.v` unchanged since the tag; not run again |

  Consequence for a hint: under the retirement-aware hint a port without a hint can wait as long as the hinted port keeps asking AND stays hinted, which ends
  when the hinted port's requests on the retiring entry end (finite if they complete: docs/73, assumptions X1 and P1 to P3). Under static levels the
  low-level port has no bound at all. All assumptions are the arbiters' own: the bank is used in every cycle in which somebody asks, and a request persists.
- **Cost of the hint logic** (section 5): a function of the entry states and outstanding counts, 11 levels of two-input functions at 8 entries and 19 at 16, from
  registers to the hint, plus one flip-flop per port in the top. No path from a request or a control operation into the hint.
- **Control-channel contention:** 0 wait cycles in every run (one manager port; the PE's seal by completion and the agent's operations rarely coincide).
