#!/bin/sh
# Reproduce results/pe1_2/ from a clean checkout. Tools: verilator >= 5.020, cmake, a C++17 compiler, python3 with numpy pyyaml pytest, yosys + yosys-smtbmc + z3.
set -e
cd "$(dirname "$0")/../.."
git describe --tags --always
python3 tools/pe1_2.py baseline       # the PE-1.1 baseline tag and that the historical results are untouched
python3 tools/pe1_2.py unit           # RTL of every organisation against its cycle-exact model
python3 tools/pe1_2.py screen         # analytical screening (seconds)
python3 tools/pe1_2.py legal          # contract-legal baseline beside the historical runs (builds every historical link configuration)
python3 tools/pe1_2.py reduced        # 1296 RTL runs on 90 hardware points, 8x8 and 16x16
python3 tools/pe1_2.py target         # 64x64 runs of A, C, D on 24 hardware points (long)
python3 tools/pe1_2.py differential   # C++ against SV
python3 tools/pe1_2.py protocol       # protocol scenarios on every organisation, both benches
python3 tools/pe1_2.py formal         # bounded checks, induction attempts, seeded bugs (long)
python3 tools/pe1_2.py synth          # synthesis and measured path depths
python3 tools/pe1_2.py regression     # the 186 historical runs, both harnesses (long)
python3 tools/pe1_2.py traces         # trace experiments
python3 tools/pe1_2.py summary        # pareto.csv, manifest.json, analysis.md, report.html, summary.json
python3 -m pytest tests/unit tests/protocol tests/integration -q
