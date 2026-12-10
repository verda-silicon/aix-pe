"""AIX v2 analytical performance / NoC / PPA model (docs/00-overview.md, deliverables 12-15).

Everything numeric that is not derived lives in `assumptions.py` with a source and a confidence tag; `workloads.py`
holds published model shapes; `hardware.py` the v2 configuration space (PE, die, system); `noc.py` the mesh
analytics (hop counts, XY-routed link loads, collective costs); `perf.py` the roofline-style phase model (prefill,
decode, MoE, attention) with placement; `ppa.py` the 4 nm area / power estimate; `dse.py` the sweeps that write
results/. Run `python -m model.aixv2.dse` from the repository root.

Evidence levels used throughout: MEASURED (v1 RTL / simulator), SIMULATED (TCTA cycle model), ANALYTICAL (this
model), ASSUMPTION (a number from a public source or an engineering estimate, listed in assumptions.py).
"""
