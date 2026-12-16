# Retrospective disclosure: four development solver runs of the writer-index correction that are in no ledger

Written on 2026-12-15, AFTER the fact, by instruction of the owner (docs/76 section 6). This is a disclosure, not evidence. Nothing below is a reconstructed
record, and none of it is to be read as a contemporaneous ledger entry.

- **What happened.** During the writer-index correction of the contract (AQ-1, revision 4; commit `bc7d34c`) four development invocations of
  `formal/pe1_5d.py` were made while the driver still wrote to `results/pe1_5d/formal/`, the closed record of stage d. Their ledger lines were appended there.
  To keep the stage-d record as it was at review stop 3, `results/pe1_5d` was restored from commit `df7ac65`, which removed those four lines. The driver was
  then pointed at `results/pe1_5d1/formal/`.
- **What is remembered of them, without a record:** the checks were the table at 1, 2 and 3 ports (`own_table_r2_p1`, `own_table_r2_p2`,
  `own_table_r2_p3_gw1`) and the seeded bug `bug_own_writer_index_not_checked`; development mode; about 40 seconds of solver time in all; no timeout. Their
  exact start times, seconds and outcomes line by line are NOT available.
- **What stands in the record instead:** the same four checks were run again as recorded runs in the refinement's formal pass and are in
  `results/pe1_5d1/formal/own.json`, `bugs.json` and `ledger.jsonl`. Those recorded runs, not the lost ones, are the evidence cited in docs/71.
- **Effect on budgets:** the refinement's ledger shows 3.40 h of its 12 h; with the unrecorded runs the true figure is about 40 s higher.
