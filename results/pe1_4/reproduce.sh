#!/bin/sh
# PE-1.4: every result of this directory again (docs/29 to docs/34). Tools: verilator >= 5.020, cmake, a C++17 compiler, python >= 3.10 with numpy and pyyaml, yosys, yosys-smtbmc, z3.
# Long: the regression step repeats the suites of the earlier phases, the formal step runs six solver processes side by side.
set -e
cd "$(dirname "$0")/../.."
python3 tools/pe1_4.py baseline manifest          # the baseline record; the fixed lists of every stage
python3 tools/pe1_4.py unit bugs protocol         # S0: the L1 unit bench (grid and directed tests), seeded bugs, the protocol pair in C++ and SystemVerilog on the RTL L1
python3 tools/pe1_4.py screen                     # S1: the L1 design space in the unit bench
python3 tools/pe1_4.py reduced target target_added heldout      # S2, S3, the runs added after the first results, held out
python3 tools/pe1_4.py formal synth               # formal checks with seeded bugs; generic synthesis and path depths
python3 tools/pe1_4.py regression audit           # the earlier phases again against their records; the audit of the L1 RTL
python3 tools/pe1_4.py summary                    # summary.json, analysis.md, report.html
python3 tools/report.py                           # the generated tables of docs/30 to docs/34
