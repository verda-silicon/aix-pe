# 13. PE-0 acceptance review

The acceptance criteria of the PE-0 brief, each with the evidence that exists in this repository. The table is generated from the
result files (`make docs`); a criterion whose evidence file is missing or negative shows as not met.

<!-- GEN:acceptance_table -->
| # | Criterion | Evidence | Status |
|---|---|---|---|
| 1 | The new private repository exists and is independently buildable | `verda-silicon/aix-pe`; CI builds and tests it from a clean checkout: CI result not recorded yet | **NOT met** |
| 2 | The exact source commit and migration provenance are documented | commit `7d3cf502a591`; 173 files with source path and SHA-256 in `provenance/manifest.json`; docs/01 | **met** |
| 3 | Existing validated RTL migrated without unexplained behavioral changes | 16 RTL files byte-identical to the source blobs; 184 of 184 recorded runs reproduce their cycles | **met** |
| 4 | The existing SystemVerilog simulation flow works in the new repository | 2 of 2 commands of the unchanged harness reproduce their records (docs/10) | **met** |
| 5 | A standalone C++ Verilator executable has been built and successfully executed | `build/<config>/pe_sim`; 15 of 15 kept experiments pass; 186 suite runs | **met** |
| 6 | Representative workloads pass differential testing between the old and new harnesses | 186 of 186 runs identical in every output file and counter | **met** |
| 7 | Required baseline regressions reproduced, or remaining failures documented | baseline 6 of 6; regress 90 of 90; validate 88 of 88; pe_point 2 of 2; no open failure | **met** |
| 8 | Performance counters and raw Perfetto traces generated from actual simulations | 15 of 15 experiments under `results/pe0/` with counters.json, tile_metrics.csv, events.jsonl.gz, perfetto.json; catalog of every counter (docs/07) | **met** |
| 9 | Selected synthesis and formal results reproduced | 11 of 11 synthesis records identical; formal verdicts equal to the records (arbiter: BMC + induction; semaphore engine: BMC) | **met** |
| 10 | Hardware configuration is centralized and versioned | `config/*.yaml` with `config/schema.yaml`; generated definitions for SystemVerilog, C++ and Python; the simulator checks the file it was built from (docs/04) | **met** |
| 11 | CI passes its required checks | CI result not recorded yet | **NOT met** |
| 12 | Known limitations and unimplemented hardware are explicitly documented | docs/11, docs/02, docs/03 | **met** |
<!-- /GEN -->

If any row above says "NOT met", PE-0 is incomplete.

Not part of the criteria but worth the reviewer's attention:

- `rtl/matrix_subsystem_top.sv` is the one new piece of RTL: wiring that existed only inside the bench. Its evidence is the
  identity of every output with the bench's own wiring over the suites (docs/10), not an independent review.
- The suite `pe_point` is new stimulus (the candidate point of `config/pe.yaml`), not a reproduction; it has no aix-arch record.
- What does not exist is in docs/11; the proposed order of work is in docs/12. PE-1 has not been started.
