"""Layer 2, cycle-level model (docs/05_simulation_framework.md): the cycle model of aix-arch (model/cycle/p522_model.py, unchanged),
run for a workload of this repository.

    predict(w) -> dict(cycles, tile_completion_cycles, utilization, useful_macs, counters)

The cycle model does not read operand data or addresses; it works on the description the workload was generated from
(architecture point and scenario of the aix-arch experiment). A workload names that description in its `source` section, and this
adapter rebuilds it with the unchanged generator. A workload without such a section (written by hand) cannot be run through the
cycle model in PE-0; predict() then raises LookupError. Evidence class: CYCLE-SIMULATED.
"""
import os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))


def predict(w):
    import suites as SU
    src = w.get("source") or {}
    if src.get("suite") not in SU.SUITES:
        raise LookupError(f"workload {w.get('id')}: no cycle-model description (source.suite)")
    ent = next((e for e in SU.entries(src["suite"]) if e[1] == src["config_id"]), None)
    if ent is None:
        raise LookupError(f"workload {w.get('id')}: {src['config_id']} is not in suite {src['suite']}")
    run = SU.prepared_run(src["suite"], ent, os.path.join(ROOT, "build", "legacy_work", src["suite"]))
    m = SU.legacy()["E"].model_run(run, max_cycles=w["sim"]["max_cycles"])
    return dict(cycles=m["cycles"], tile_completion_cycles=[t["completion_cycle"] for t in m["tiles"]], utilization=m["utilization"], useful_macs=m["useful_macs"], counters=m["counters"])
