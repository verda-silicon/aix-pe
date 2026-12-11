#!/usr/bin/env python3
"""One-version run of tools/fwd_versions.py inner against results/pe1_1/stimulus/tb_fwd_versions.json: the deterministic bench must give the
recorded result and applied-stimulus hash under whatever Verilator runs it; the original bench must pass; every seeded bug must be detected."""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
new = json.loads(open(sys.argv[1]).read().strip().splitlines()[-1])
rec = json.load(open(os.path.join(ROOT, "results", "pe1_1", "stimulus", "tb_fwd_versions.json")))["host"]
ok = all(new["corrected"][f] == rec["corrected"][f] for f in ("F4", "F16")) and new["stimulus"] == rec["stimulus"]
ok &= all(x["passed"] for x in new["original"].values()) and all(b["original_detected"] and b["corrected_detected"] for b in new["seeded_bugs"].values())
print(new["verilator"], "corrected:", new["corrected"]["F4"], "\nrecord   :", rec["corrected"]["F4"], "\noriginal :", new["original"]["F4"], "\n", "as recorded" if ok else "DIFFERENT FROM THE RECORD")
sys.exit(0 if ok else 1)
