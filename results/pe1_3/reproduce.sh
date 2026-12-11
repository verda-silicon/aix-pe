#!/bin/sh
# Reproduce results/pe1_3/ from a clean checkout. Tools: verilator >= 5.020, cmake, a C++17 compiler, python3 with numpy pyyaml pytest, yosys + yosys-smtbmc + z3.
set -e
cd "$(dirname "$0")/../.."
git describe --tags --always
python3 tools/pe1_3.py baseline       # the PE-1.2 baseline tag; historical results, imported files and historical configurations untouched
python3 tools/pe1_3.py unit           # read-out path RTL against the cycle model; the PE-1.2 ingress unit bench
python3 tools/pe1_3.py protocol       # bidirectional protocol pair: C++ and SV logs identical, reference checker
python3 tools/pe1_3.py rx             # the extended interconnect against the imported one
python3 tools/pe1_3.py screen         # stage S1: screening with the cycle model (seconds)
python3 tools/pe1_3.py reduced        # stage S2: full workloads at 8x8 and 16x16
python3 tools/pe1_3.py target         # stage S3: 64x64 with 64-byte words (long builds)
python3 tools/pe1_3.py heldout        # held-out workloads on the reference and the candidate point
python3 tools/pe1_3.py formal         # miter, engine, arbiter, seeded bugs (long: some checks have an hour of solver budget)
python3 tools/pe1_3.py synth          # synthesis and measured path depths
python3 tools/pe1_3.py regression     # the 186 historical runs in both harnesses, and the PE-1.2 experiments again (long)
python3 tools/pe1_3.py traces         # trace experiments with Perfetto timelines and waveforms
python3 tools/pe1_3.py versions       # the quick set under Verilator 5.020 in the container of tools/docker (skipped without Docker)
python3 tools/pe1_3.py summary        # pareto.csv, manifest.json, analysis.md, report.html, summary.json
python3 -m pytest tests/unit tests/protocol tests/integration -q
