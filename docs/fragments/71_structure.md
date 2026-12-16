**How far these numbers can be trusted.** Proxy (a), the area-oriented NAND2 mapping stage d used, moves by 10 to 20 levels when logic that is NOT on a path
changes: the combinational reference's "request -> answer" was 69 in the stage-d record, 74 and then 86 in two runs of this refinement whose only differences were
an unused port and a refactoring of the checks into functions. Differences of that size between variants in proxy (a) are therefore not evidence. Proxy (b) maps
into two-input lookup tables with a depth-oriented mapper and is steadier; it still cannot restructure the carry chains of the adders and comparators, so it
overstates arithmetic depth for both variants alike. Neither is timing. What follows is read from (b) and from the structure of the logic, and (a) is shown for
continuity with docs/67.

**What each variant changes, structurally:**

| path | combinational reference | registered control (`OWNRC`) | registered check (`OWNPR`) | both |
|---|---|---|---|---|
| R2: write request -> a control operation's answer (clause CT-3 as built) | 67 levels (b) | **does not exist**: a SEAL's answer depends on registers only; the write of that cycle is held | still there (62) | does not exist |
| control operation -> its answer | 37 | **4**, from registers | 37 | 4 |
| request -> registers (the longest path group of the port) | 73 | **63** | 73 | **59** |
| R1: request -> channel valid and refusal | 56 | 56 | 49 | 51 |
| floor: the port guards alone (mechanisms off) | 37 (to registers 43) | | | |

- **Registered control removes R2 entirely and shortens the port's longest path group by about a seventh** (73 to 63). This is the path docs/67 found
  unexpectedly; it is gone by construction, not by mapping luck: no request signal reaches the control answer.
- **The registered check moves the table's check out of the acceptance path** (at the table alone, request -> verdict falls from about 50 levels to about 20,
  in both proxies) **but the port gains little** (56 to 49): the port guard's own checks (the window comparison behind the same end-address addition, 37 levels on
  its own) are in that path with or without the table, and the comparison of the request with the verdict's key and the code multiplexing sit beside them.
  The remaining distance to the floor is the guard's arithmetic and the accounting it feeds. Registering THAT is experiment XF4 of stage f and outside this
  refinement (docs/70 section 1).
- **New paths, reported as required:** with the registered check a client's `ready` depends combinationally on its own request (the key comparison: 9 to 11
  levels in (b)); with registered control, on the token of its write (the hold: 5 levels). Both are short; both are a valid -> ready dependency that the
  reference does not have, and a client must not make its `valid` depend on that `ready` combinationally. The PE's controllers and the agent do not.
- **Cost in state:** +59 flip-flops for registered control (the waiting operation and the answer); +236 for the registered check at two ports (two verdicts per
  port with a 48-bit key each); +295 for both, on 1,176.
