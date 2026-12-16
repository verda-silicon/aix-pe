What is new for the refinement, and its class:

| obligation (docs/70 section 3) | where | class |
|---|---|---|
| FR1 to FR4, FR11: no time-of-check to time-of-use window (a check that succeeded, then RELEASE, a manager's flush or reset, reuse of the region, a generation change before admission; a request changed while offered) | R1 of the table: a valid verdict IS the combinational check of its fields on the table as it is, and what the port is told about the PRESENTED request is what the reference would say in that cycle. Every input free | INDUCTIVE in each registered mode at three configurations and with the L1's reset; covers of each situation reached |
| FR5: a pending request leaves nothing at a flush | T2 (exact counts) with the registered check: nothing counts a verdict | INDUCTIVE |
| FR6, FR9: every accepted control operation is linearized once and answered once, to its port, or cancelled with its port | R2 of the table; the guard variant B with the answer in any later cycle or never | INDUCTIVE |
| FR7: SEAL pending while writes arrive | T5 with registered control under E-d (a held write is not accepted: the front's wiring), and the seeded bug that removes the hold | INDUCTIVE; the bug refuted |
| FR8: SEAL, RELEASE and a writer's completion in one linearization cycle | T6 (the transitions of CT-7) with registered control; covers | INDUCTIVE |
| FR10: the writer index | T1 at 1 and 3 ports; the unit bench at 3 ports | INDUCTIVE |
| FR12: the compositions with both registered | the DMA-OUT path under ownership; the table with the two-port L1 at bound 12 | BOUNDED |
| FR13: the modes off | 1,200 mechanism-off runs; the unit suite | identical records |

**Assumptions of the table's proof in the registered modes**, beyond E-a to E-c of stage d: E-d (a write that is held is not accepted) and E-e (the range is a
function of the request key). Both are wiring of `rtl/l1/l1_front.v` and are exercised, not proved, by the bounded compositions.

**Two checks of the first recorded run of group `reg` were counterexamples of the HARNESS, not of the RTL**, and are recorded as such: with registered control the
answer of an ACQUIRE comes in the first cycle in which the entry is WRITING, and the harness's reference (built from the control channel's answers) was a cycle
late. The harness was corrected (the reference now takes the arguments of an ACQUIRE answered in the current cycle) and the group was run again; a counterexample is
not a timeout and running a corrected check again is not a restart of a timed-out one. One seeded bug's text had gone stale with the same harness edit and stopped
the first run of group `bugs` before it wrote a record; it was corrected and the group run again.
