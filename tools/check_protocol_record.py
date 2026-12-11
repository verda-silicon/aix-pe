#!/usr/bin/env python3
"""A protocol run (tools/protocol.py --out DIR) against results/pe1_1/protocol/protocol.json: same stimulus, same transaction log, same verdicts.
Used by CI, which runs another Verilator version than the record: the logs must not depend on it."""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import gen_params as GP, protocol as PR
rec = json.load(open(os.path.join(ROOT, "results", "pe1_1", "protocol", "protocol.json")))
bad = n = 0
for cfg in ("proto", "proto_b8"):
    r = PR.run(os.path.join(ROOT, "config", cfg + ".yaml"), out=sys.argv[1])
    for k, v in rec["configurations"][cfg]["scenarios"].items():
        n += 1
        x = r[k]
        if (x["stimulus_sha256"], x["log_sha256"], x["passed"], x["cpp_and_sv_logs_identical"]) != (v["stimulus_sha256"], v["log_sha256"], v["passed"], True):
            bad += 1; print("DIFFERS from the record:", cfg, k)
print(f"{n} scenario runs, {bad} differ from results/pe1_1/protocol/protocol.json")
sys.exit(1 if bad else 0)
