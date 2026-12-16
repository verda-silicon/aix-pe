**Outcome in one paragraph.** Stage f.2 did what docs/80 authorized, inside both budgets (workload runs: 130 of 180, none of them development or
contingency; formal: see section 6). **The candidate passes integrated validation at 64 x 64** (59 runs) and its neighbourhood has one cliff, the external
request latency in interaction with the agent's in-flight limit and credits. **Read latency 4 is implemented and verified** with latency 1 and 2 unchanged
against their records. **`L1ORG = 1` is cycle-identical to the reference** in every matched pair and cheaper in generic logic; it is not adopted.
**Path attribution** is done for the L1 at 64-byte words and the integrated subsystem at 8 x 8; the 64 x 64 top did not complete the generic flow.
**Model V2** (latency overlap, credit pool) meets the pre-registered criterion on all 32 holdout runs where V1 fails on 21; it is not adopted.
**Formal closure:** "no unauthorized write" is established for unbounded time by a composition of four inductive lemmas; the agent's composed progress
bound is machine-checked by induction on a potential function, under stated zero-delay service assumptions; the READ half of the bank-level ownership proof
is NOT established (two lemmas are not inductive), so the three stage-d timeouts are discharged for their write properties only. **Unfavourable or open:**
no reduced-scale workload exists for the candidate; the stage-a round-trip invariant was not taken to latency 4; AC-70 stays partial; no CI result; no
Docker validation. Nothing is frozen; no PASS is declared.
