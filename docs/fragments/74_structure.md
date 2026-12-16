- **The agent is about 1,070 flip-flops and 3,400 two-input functions** at queues of 4 and 2 operations in flight per direction; the queues dominate (622
  flip-flops at depth 2, 1,878 at depth 8: an operation record is about 100 bits and there are three queues). The credit mode costs nothing visible (within 1 %
  of logic, no depth). Four in flight per direction and 8 credits: +113 flip-flops.
- **Its longest path group is 28 levels, register to register**, far below the port's acceptance logic (61). It is not on the PE's critical path.
- **Combinational paths THROUGH the agent, reported as dependencies:** L1 to L1 (14 levels: a refusal or an acceptance of the L1 in the cycle of the request
  steers the next request), L1 to external and external to L1 (8 to 9 levels: the data is passed through, `take` and `count` in the same cycle, with no buffer of
  the agent's own), external to external (14 to 15), software to software (10 to 12: the class of the offered operation selects the queue whose space gives
  `o_ready`). The pass-through of data means the external link and the L1's word interface are in one combinational path group; a real external interface
  would put a register or a FIFO there, and this stand-in does not.
- **The table with the hint output** is the table of docs/71 (584 flip-flops at 8 entries with registered control); the hint adds no state and a path of 11
  levels (19 at 16 entries) from registers only. The port's acceptance logic in the provisional configuration on the files of stage e: request to registers 61
  levels, request to answer 54 (docs/71 measured 63 and 56 on the files of the refinement; the difference is the mapper's, nothing on those paths changed).
