#!/bin/sh
# Reproduce results/pe1_1/ from a clean checkout. Tools: verilator >= 5.020, cmake, a C++17 compiler, python3 with numpy pyyaml pytest, yosys + yosys-smtbmc + z3;
# for the two-version stimulus check also Docker (tools/docker/verilator-5.020.Dockerfile).
set -e
cd "$(dirname "$0")/../.."
git describe --tags --always
docker build -q -t aix-pe-verilator-5.020 -f tools/docker/verilator-5.020.Dockerfile tools/docker || echo "no Docker: the 5.020 half of the stimulus check will be reported as not verified"
python3 tools/pe1_1.py baseline       # the PE-0 baseline and what changed since
python3 tools/pe1_1.py synth          # every synthesis job (about 20 minutes; sem_engine is most of it)
python3 tools/pe1_1.py critpath       # critical-path attribution (about 10 minutes)
python3 tools/pe1_1.py stimulus       # tb_fwd under both Verilator versions
python3 tools/pe1_1.py formal         # contract checks and the PE-0 proofs (about 15 minutes)
python3 tools/pe1_1.py protocol       # protocol scenarios, C++ and SV benches
python3 tools/pe1_1.py regression     # 186 runs, both harnesses, monitors on (long: ~60 hardware points are built, 64x64 included)
python3 tools/pe1_1.py profile        # trace scenarios with artifact sets
python3 tools/pe1_1.py summary        # summary.json, analysis.md, report.html
python3 -m pytest tests/unit tests/protocol tests/integration -q
