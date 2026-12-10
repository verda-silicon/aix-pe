#!/bin/sh
# Phase 5.2.4e: the three stages and the report (docs/58). Run from the repository root. Needs python3 (3.11), Verilator (for stage 3).
set -e
python3 tb/p524e.py space      # dse_config.yaml
python3 tb/p524e.py screen     # stage 1 -> analytical_screening.csv.gz, screening_summary.json            (seconds)
python3 tb/p524e.py explore    # stage 2 -> cycle_dse_results.csv.gz, pareto_frontier.csv, exploration_summary.json (resumes from the saved rows; about 20 minutes from nothing)
python3 tb/p524e.py select     # the RTL validation set with predictions -> rtl_selection.json                (commit before the next step)
python3 tb/p524e.py validate   # stage 3 -> workloads/validate/, rtl_validation.csv, validation_summary.json   (about 2 minutes)
python3 tb/p524e.py regress    # the new mechanisms at 8x8 -> rtl_tests.json
python3 tb/p524e.py mutants    # seeded bugs -> rtl_tests.json
python3 tb/p524e.py earlier    # phases 5.1 to 5.2.4d on the current sources -> earlier_phases.json
python3 tb/p524e_report.py     # analysis.md, report.html, plots, traces, compiler_cost_model.json, profiling_manifest.json
