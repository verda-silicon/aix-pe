**No design logic changed in stage f.3.** Six RTL files changed, each only inside `ifdef FORMAL...` blocks (formal statements) or by formal-only observation
ports that exist under such a define: `rtl/l1/l1_rd.v`, `l1_wr.v`, `l1_own.v`, `l1_front.v`, `l1_guard.v`, `rtl/sys/sys_agent.v`. A unit test strips every
`ifdef FORMAL...` block and compares the rest of every RTL file with stage f.2's final commit `945b0d3`: byte-identical
(`tests/unit/test_pe1_5f3.py::test_no_design_logic_changed_in_stage_f3`). Simulation and synthesis do not define these macros, so the RTL they see IS that of
stage f.2: its workload runs, unit grids, protocol benches and the 1,200 mechanisms-off records apply unchanged, and no workload run of this stage's budget
of 24 was needed. No reachable correctness defect of the design was found; no RTL correction was made.

| file | what was added (formal only) |
|---|---|
| `rtl/l1/l1_rd.v` | the CORRECTED flush statement with its since-reset flag (and, by a define, the same statement as an assertion); "a request stays on the lanes only while a word of it is not issued"; observation ports `fj_*` (`FORMAL_RDJ`); the service lemma V3 (`FORMAL_RD_SVC`) |
| `rtl/l1/l1_wr.v` | the service lemmas V1, V2 (`FORMAL_WR_SVC`), with the lane-grant bound and "no zero-word request" as their named assumptions |
| `rtl/l1/l1_own.v` | observation of the watched read (`FORMAL_RDJ`); the four environment assumptions E-a to E-d as ASSERTIONS under `FORMAL_OWN_ENV_ASSERT` |
| `rtl/l1/l1_front.v` | observation of the read-end tracker (`FORMAL_RDJ`) |
| `rtl/l1/l1_guard.v` | the read channel's flush monitor, copied, with the statement asserted (`FORMAL_GFL`) |
| `rtl/sys/sys_agent.v` | the potential with bounded service delays (`FORMAL_AGT_POTD`) |

**Corrections that are NOT design corrections, each found by a solver run and kept on the record (ledger, docs/86 additions):** the harness's own counter
of later acceptances wrapped (an unreachable harness state); the agent potential's alternation term had to be the alternation bit; the write service lemma's
stall statement was off by one cycle and needed "no zero-word request", which the guard guarantees.
