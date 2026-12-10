import json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
for p in (ROOT, os.path.join(ROOT, "tools"), os.path.join(ROOT, "sim", "profiling")):
    if p not in sys.path:
        sys.path.insert(0, p)
WLDIR = os.path.join(ROOT, "tests", "workloads")
INDEX = json.load(open(os.path.join(WLDIR, "index.json")))["workloads"]
SMALL = [w for w in INDEX if w["suite"] == "regress"]
