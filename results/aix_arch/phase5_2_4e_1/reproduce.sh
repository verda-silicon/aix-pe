#!/bin/sh
# Phase 5.2.4e.1 (docs/59). Run from the repository root. Needs python3 (3.11), Verilator, Yosys with yosys-smtbmc and z3.
set -e
python3 tb/p524e1.py baseline     # the six phase-5.2.4e observations, cycle model and RTL        -> baseline_reproduction.csv, workloads/baseline/
python3 tb/p524e1.py plan         # the experiment plan                                            -> dse_config.yaml
python3 formal/warb.py            # the write arbiter: bounded model checking, k-induction, bugs    -> forward_progress_formal.json
python3 tb/p524e1_synth.py        # incremental synthesis                                          -> synth.json, synthesis_summary.csv
python3 tb/p524e1.py explore      # groups A to E in the cycle model (about two minutes)           -> arbitration_results.csv, physical_link_results.csv, buffer_sizing_results.csv, pareto_frontier.csv
python3 tb/p524e1.py bounds       # analytical bandwidth requirements beside the simulated cycles  -> analytical_bounds.csv
python3 tb/p524e1.py select       # the RTL validation set with predictions (commit before the next step) -> rtl_selection.json
python3 tb/p524e1.py validate     # RTL                                                            -> workloads/validate/, rtl_validation.csv
python3 tb/p524e1.py regress      # the new mechanisms at 8x8 against the cycle model              -> rtl_tests.json
python3 tb/p524e1.py mutants      # seeded faults                                                  -> rtl_tests.json
python3 tb/p524e1.py progress     # forward progress: proven, bounded by measurement, not observed -> forward_progress_results.json
python3 tb/p524e1.py earlier      # phases 5.1 to 5.2.4e on the current sources                    -> earlier_phases.json
python3 tb/p524e1_report.py       # analysis.md, report.html, architecture_decisions.md, plots, traces, compiler_cost_model.json, profiling_manifest.json
