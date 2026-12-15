```
python3 -m pytest tests/unit -q                       # unit tests: structure, provenance, the contract's reference checker
python3 tools/lint.py                                 # Verilator lint, every configuration, the stage-d parameter settings included
python3 tools/own_unit.py                             # XD1  -> results/pe1_5d/own_unit.json
python3 tools/pe1_5d_protocol.py                      # XD2  -> results/pe1_5d/protocol/ (C++ and SystemVerilog)
python3 tools/pe1_5d_protocol.py bugs                 # XD5, simulation -> results/pe1_5d/protocol/seeded_bugs.json
python3 tools/pe1_5d.py off                           # XD3  -> results/pe1_5d/off.json
python3 synth/pe1_5d.py                               # XD4  -> results/pe1_5d/synthesis.json
python3 tools/pe1_5d.py perf-manifest                 # XD6: the list (committed before the runs)
python3 tools/pe1_5d.py perf                          # XD6  -> results/pe1_5d/perf.csv
python3 formal/pe1_5d.py --only GROUP [--jobs N]      # groups: cfg pathcfg own ownl1 guardb engb dmain ownpath bugs -> results/pe1_5d/formal/GROUP.json, ledger.jsonl
python3 tools/pe1_5d_report.py [--check]              # this document
```
Tools: Verilator 5.054, Yosys 0.71 with yosys-smtbmc and z3, Python 3.11, local machine. Manifest: `spec/pe1_5/experiment_manifest.yaml` version 4 (stage d: XD1 to XD6).
Contract: `docs/60`, `spec/pe1_5/ownership_contract_v1_proposed.yaml`. Reference checker: `model/reference/own_contract.py`.
