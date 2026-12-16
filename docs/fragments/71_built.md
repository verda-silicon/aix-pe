| variant | parameter | what is registered | what the client sees |
|---|---|---|---|
| registered permission check | `L1OWNPR = 1` (clauses RP-1 to RP-5) | the verdict of the request a port presents, with the request's key (byte address and length) and token; invalidated at any edge at which its entry changes state | `ready` is low until a valid verdict for exactly the presented request exists: a new request waits one cycle; then it is accepted or refused in one cycle, on the state at the start of THAT cycle |
| registered control operations | `L1OWNRC = 1` (clauses RC-1 to RC-7) | the accepted operation waits one cycle and is linearized in the next; its answer is registered | the answer comes at `rc_rvalid`, two cycles after the acceptance; a write of an entry whose SEAL is being linearized is held for that one cycle |

Changed files: `rtl/l1/l1_own.v` (both variants; the permission checks became two functions so that the formal block can state "a valid verdict is the
combinational check of its fields"), `rtl/l1/l1_front.v` (the clients' `ready` is now taken from the front; with both parameters 0 it is the guard's),
`rtl/dma/l0_dma_out_guard_b.v` (the seal by completion waits for `rc_rvalid`), `rtl/matrix_subsystem_top.sv` (parameters, the answer pin, the clients' ready). The
contract's revision 4 (docs/60 section 18) was committed before this RTL (`bc7d34c`), with the writer-index correction of AQ-1.

**The authorization boundary is unchanged** in both variants: a request is authorized in the cycle the port guard accepts it. A pending verdict is not a lease: it
is counted nowhere, holds no entry, delays no retirement and needs no cancellation (RP-4). A reservation at check time was considered and not built (docs/70
section 1): it would move the boundary ahead of the L1's acceptance and need a cancellation path, a lease table by another name. Nothing was changed towards the L0.

**Two things were corrected during the refinement and are recorded:**

1. *The first variant of the registered check did not shorten anything.* It compared the presented request with the verdict's on the computed word range, which
   sits behind the 33-bit end-address addition, so the addition stayed in the acceptance path (its figures are kept in section 2). The variant measured here
   compares the raw request (byte address and length) and keeps the guard's own verdict out of the valid path. The formal property R1 was re-proved for it with one
   more stated assumption (E-e: the range is a function of the key).
2. *The stage-d ledger.* Four development runs of the writer-index correction were first appended to `results/pe1_5d/formal/ledger.jsonl`, the closed record of
   stage d; the file was restored from `df7ac65` and the formal driver now writes to `results/pe1_5d1/formal/`. Those four runs (the table at 1, 2 and 3 ports and
   the writer-index seeded bug, about 40 s of solver time) are therefore in no ledger; the same checks are in the recorded run below.
3. *The record of the seeded bugs in simulation.* The tool wrote its two records under the name of the last seeded bug instead of `seeded_bugs.json` and
   `seeded_bugs_registered.json` (a shadowed variable), and those records were of the first variant of the registered check. They are kept, renamed
   `seeded_bugs_first_variant.json` and `seeded_bugs_registered_first_variant.json` (13 of 13 and 4 of 4 detected). The tool was corrected and the seeded bugs
   were run again; that run was made after stage e had added the urgency hint output to `rtl/l1/l1_own.v` and `rtl/l1/l1_front.v` (an output and a formal
   block; no logic of the refinement changed), so the record in section 4 is on those files.
