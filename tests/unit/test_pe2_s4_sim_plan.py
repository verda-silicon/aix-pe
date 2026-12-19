"""The Stage 4 simulation plan and scenario generators (docs/271): pure Python; nothing is built or run."""
import collections, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
import pe2_s4_plan as PL, pe2_s4_directed as D  # noqa: E402

def test_plan_counts_and_ceiling():
    A = PL.sim(); assert json.load(open(os.path.join(ROOT, "results/pe2_s4/plan_sim.json")))["sim"] == json.loads(json.dumps(A)) and len([p for p in A if p.get("stage") != "4.1"]) - 212 == len(PL.RERUNS) + len(PL.DIAG) <= 24 and len([p for p in A if p.get("stage") == "4.1"]) == 26 <= PL.CEILING_S41
    P = [p for p in A if "rerun_of" not in p and "diagnostic_of" not in p and p.get("stage") != "4.1"]; c = collections.Counter(p["group"] for p in P)
    assert c == {"P-H": 52, "P-R": 30, "P-L": 28, "P-K": 18, "P-X": 36, "P-N": 30, "P-S": 12, "P-E": 6} and sum(c.values()) - 6 == 206 and 206 + 6 + 24 == PL.CEILING == 236
    assert PL.ALLOC["SIM-M"]["total"] + PL.ALLOC["SIM-S"]["total"] == 236 and all(p["allocation"] == ("SIM-S" if p["group"] == "P-E" else "SIM-M") for p in P)
    assert {p["size"] for p in P if p["group"] == "P-S"} == {"8", "16", "64"} and sum(p["size"] == "64" for p in P if p["group"] == "P-S") == 2

def test_scenarios_generate_deterministically_and_the_oracle_accepts_them():
    P = [p for p in PL.sim() if p.get("bench") == "directed4" and p["size"] in ("4", "8")]; assert len(P) > 50
    for p in P:
        a, b = D.generate(p), D.generate(p); assert a.text() == b.text() and a.text().endswith("E\n"), p["name"]
        assert a.observe or a.exp, p["name"]
    cov = collections.Counter()
    for p in P: cov.update(D.generate(p).cov)
    for k in ("fault_at_first", "fault_at_cont", "fault_at_last", "ack_accepted", "abort_in_error", "abort_live", "abort_final", "abort_staged", "dual_product_completed", "simultaneous_starts", "mode_change_empties_committed_other",
              "mode_change_refused_own_configuration", "mode_request_not_ready_in_error", "mode_request_not_ready_live", "refused: AM-3 block length", "refused: K-1 declared total", "refused: K-5 continuation would reach the total",
              "refused: K-5 final block not at exact completion", "refused: L-5 association", "refused: AM-7 product ERROR", "refused: L-1 product not IDLE", "refused: L-4 no live product", "refused: R-2 a product block uses references", "KT_32768", "KT_129", "KT_130"):
        assert cov[k] > 0, k
