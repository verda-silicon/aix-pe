**Selection, by the rule of docs/70 section 2** (a registered variant is proposed only if it shortens the longest affected path group by a meaningful amount, not
one isolated path, creates no longer path elsewhere, passes every obligation, and costs less than 2 % in mean total cycles):

| variant | longest affected path group | new longer path | obligations | mean cycles | decision |
|---|---|---|---|---|---|
| registered control operations | request -> registers 73 to 63; R2 removed; control answer 37 to 4 | none | all met | +0.02 % | **selected, provisionally** |
| registered permission check | request -> registers 73 to 73; request -> answer 56 to 49 | none (a short valid -> ready dependency) | all met | +0.02 % | **not selected**: one path group moves a little, the longest does not; +236 flip-flops; one cycle per new request |
| both | request -> registers 73 to 59 | none | all met | +0.04 % | not selected over registered control alone: 4 more levels saved for 236 flip-flops and the request latency |

**Provisional integration configuration for stage e: `L1OWNRC = 1`, `L1OWNPR = 0`.** Not frozen, not the product default; both parameters stay, and the
combinational implementation stays the reference.

**Findings and limits.**

1. The acceptance path's remaining depth is the port guard's own arithmetic. The registered permission check is the wrong half to register on its own; registering
   the guard's checks (XF4, stage f) is where the depth is. With both, the table's check and the guard's would leave the path together.
2. The generic area-oriented proxy is too noisy for differences of this size (section 2). A depth-oriented proxy was added; a technology flow is still missing, and
   no timing claim is made.
3. Registered control changes who wins one race (clause RC-4): a write presented in the linearization cycle of a SEAL of its region is held and then refused STATE,
   where the reference accepts the write and refuses the SEAL BUSY. Both are safe and both are in the contract; software that seals while it still writes sees
   the difference.
4. The answer of a registered control operation has no backpressure (RC-5): a client must take it in its cycle. The read-out guard and the agent do.
5. The table's inductive proof in the registered modes rests on E-d and E-e, which are wiring; the compositions that exercise them are bounded.
6. Not done here: a registered check with the guard's checks registered too; a control interface with response backpressure; sensitivity of the registered
   variants to the generation width.
