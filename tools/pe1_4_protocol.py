#!/usr/bin/env python3
"""Protocol scenarios of PE-1.3 on the L1 memory subsystem as RTL (PE-1.4, docs/32): `make pe1_4` step `protocol`.

    python3 tools/pe1_4_protocol.py [--out results/pe1_4/protocol] [--quick]

The stimuli, the two benches (sim/cpp/bidir_sim.cpp, sim/sv/protocol/tb_bidir.sv) and the reference checker are those of tools/bidir.py;
the hardware points have L1 = 1, so the RTL L1 is on both links in the place of the behavioural model. The C++ and the SystemVerilog log
must be identical, and the checker must find nothing. One scenario changes its expectation: `reset_stale_acknowledgment` needs an L1 that
keeps acknowledging across a reset of the PE, which is not a legal L1; the RTL L1 drops everything in flight at the reset, so no stale
acknowledgment exists and none may be ignored. Of the L line of a stimulus only the link widths and the outstanding limits apply to the RTL.
"""
import json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import bidir as B  # noqa: E402

OUT = os.path.join(ROOT, "results", "pe1_4", "protocol")
L1 = dict(L1=1, L1NB=8, L1DEPTH=1024, L1NP=1)
POINTS = {
    "l1_8_banks_1r1w": dict(L1),
    "l1_4_banks_1rw_latency_2": dict(L1, L1TP=0, L1RLAT=2, L1NB=4, L1DEPTH=2048),
    "l1_2_banks_1rw_two_ports_r3": dict(L1, L1TP=0, L1NB=2, L1DEPTH=4096, L1NP=2, L1POL=3, L1BND=8),
    "l1_16_banks_narrow_buffers_tagged_read_out": dict(L1, L1NB=16, L1DEPTH=512, L1RB=4, L1WF=4, L1RQ=2, L1WQ=2, DOISS=1, DOEGQ=8),
    "l1_2_lanes": dict(L1, L1NLR=2, L1NLW=2, L1RB=8, L1WF=8),
}
QUICK = ["l1_8_banks_1r1w", "l1_4_banks_1rw_latency_2"]


def run(quick=False, out=OUT):
    scen0 = B.scenarios

    def scen(hw):
        S = scen0(hw)
        if "reset_stale_acknowledgment" in S:
            S["reset_stale_acknowledgment"] = dict(S["reset_stale_acknowledgment"], expect={}, what="a reset of the PE while read-out descriptors are in flight; the RTL L1 drops what is in flight (a legal L1), so no acknowledgment of the old epoch exists; the descriptors issued again complete")
        return S
    pts0 = B.POINTS
    B.scenarios, B.POINTS = scen, {k: v for k, v in POINTS.items() if not quick or k in QUICK}
    try:
        rows = B.run(out=out)
    finally:
        B.scenarios, B.POINTS = scen0, pts0
    d = json.load(open(os.path.join(out, "protocol.json")))
    d["evidence"] = "RTL-SIMULATED in two benches with the L1 memory subsystem as RTL on both links; logs checked by the reference of contract version 2 (L1 commits matched by address)"
    d["points"] = {k: dict(B.DEV, **v) for k, v in POINTS.items() if not quick or k in QUICK}
    json.dump(d, open(os.path.join(out, "protocol.json"), "w"), indent=1)
    for f in os.listdir(out):      # the stimuli are those of results/pe1_3/protocol (tools/bidir.py writes the first point's again): one copy is enough
        if f.endswith(".stim"):
            os.remove(os.path.join(out, f))
    return rows


if __name__ == "__main__":
    a = sys.argv[1:]
    rows = run(quick="--quick" in a, out=a[a.index("--out") + 1] if "--out" in a else OUT)
    sys.exit(0 if all(r["passed"] and r["cpp_equals_sv"] for r in rows) else 1)
