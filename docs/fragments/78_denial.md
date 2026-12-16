**Every threshold is met.** T7a: every eager run has DENIED responses (48 to 888). T7b: 16 of 16 runs pass every content check and every drained byte. T7c:
external requests equal the data operations that ended OK in every run (98 and 288): a denied operation asked nothing of the external side. T7d: every
operation that was denied at least once ended OK.

- **Hypothesis H7 holds: issuing early buys nothing.** Total cycles are identical to the patient software on 1R1W banks, and +4 cycles under contention and
  slow responses: a drain cannot start before its region is sealed, and the patient software issues it in the cycle it learns of the seal.
- **The cost of impatience is retries**: with no backoff up to 9 denials per drain; a backoff of 64 cycles cuts them five-fold at no cost in cycles.
- **Backpressure**: with a response queue of 2 and a software that takes a response every fourth cycle, responses wait for a place (up to 840 cycles in all)
  and nothing is lost or reordered within a class.
- **Every denial was STATE** (a read of a WRITING region by a reader): the harness checks the code.
- **Not constructible, as stated in the plan:** an early REFILL. Before its ACQUIRE is answered the software holds no token for the region; issuing with a
  guessed token is not a legal use of the contract. Denial of refills is exercised in the unit bench (random tokens) and in the protocol scenarios of stage d.
