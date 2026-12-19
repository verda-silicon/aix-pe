"""Stage 4.2 execution release runner (tools/pe2_s42_formal.py; docs/282, docs/283): the plan stays inside the approval, the negative-control rule is strict,
the partition classification of the M-11 unwinding is as preregistered. Pure Python: builds and runs nothing."""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pe2_s42_formal as T  # noqa: E402


def test_plan_within_the_approval():
    P = T.plan42(); tot = {}                                         # a started check counts with its recorded cost, the others with their limit
    cost = {e["name"]: e["cost"] for e in map(json.loads, open(T.LEDGER)) if e["event"] == "result"}
    for p in P:
        assert p["limit"] <= 300 and p["stage"] in ("4.2", "4.3")     # 4.3: amendment 13 (docs/286), within MA-4; tests/unit/test_pe2_s43_amendment13.py
        tot[p["allocation"]] = tot.get(p["allocation"], 0) + cost.get(p["name"], p["limit"])
    assert sum(T.APPROVED.values()) == 4895
    for a, v in tot.items():
        assert v <= T.APPROVED[a], (a, v)
        assert T.ALLOC[a]["total"] == round(T.USED_AT_PREREG[a] + T.APPROVED[a], 1)
    assert sum(tot.values()) <= 4895 and len({p["name"] for p in P}) == len(P)
    assert all(p["mode"] != "induction" or p["depth"] >= 2 for p in P)


def test_plan_is_the_committed_json():
    path = os.path.join(ROOT, "results", "pe2_s4", "plan_formal_s42.json")
    assert json.load(open(path))["checks"] == json.loads(json.dumps(T.plan42()))


def test_prerequisites_are_established_or_earlier():
    P = T.plan42(); names = {p["name"] for p in P}
    ledger = [json.loads(l) for l in open(T.LEDGER)]; good = {e["name"] for e in ledger if e["event"] == "result" and e["class"] in ("PASS", "EXPECTED_NEGATIVE")}
    for p in P:
        for d in p["needs"]:
            assert d in names or d in good, (p["name"], d)
    for p in P:                                                     # every model that assumes the lifecycle list needs it at its size
        if p["model"].startswith(("g42:", "rel1", "m11u")) and not p.get("trace"):              # a diagnostic trace needs nothing (never evidence)
            s = p["model"].split(":")[-1]; assert f"e2_lc2_ind_{s}" in p["needs"], p["name"]


def test_negative_control_rule():
    t = {v: k for k, v in T.tags42().items()}
    line = lambda tag: f"formal/pe2_s42/s42_props.vh:{t[tag]}.9-{t[tag]}.80"
    assert T.negative_ok("g42:dr_canary:4x4k4", [line("p_canary")])
    assert not T.negative_ok("g42:dr_canary:4x4k4", [line("p_canary"), line("dr_lt")])
    assert not T.negative_ok("g42:dr_canary:4x4k4", [])
    assert T.negative_ok("g42:m6a_canary:4x4k4", [line("m6_ghost")])
    assert T.negative_ok("rel1_canary:4x4k4", ["u_obs.r_state", "u_obs.r_out"]) and not T.negative_ok("rel1_canary:4x4k4", ["u_obs.r_out"])
    assert T.negative_ok("m11u0_canary:4x4k4", ["u_obs.u_state"]) and not T.negative_ok("m11u0_canary:4x4k4", ["u0.a_ixr"])
    assert T.negative_ok("m2d_canary:4x4k4", ["u_obs.p_canary"]) and not T.negative_ok("m2d_canary:4x4k4", ["u_obs.l3_ref"])


def test_partition_classification():
    s = "4x4k4"
    assert T.part_of("pst", 2, s) == 1 and T.part_of("pst", 1, s) == 0 and T.part_of("sv", 3, s) == 1 and T.part_of("own", 1, s) == 0 and T.part_of("own", 2, s) == 1
    assert T.part_of("rra[5]", 0, s) == 1 and T.part_of("sea[10]", 0, s) == 1 and T.part_of("sea[5]", 0, s) == 0 and T.part_of("sea[7]", 0, s) == "none" and T.part_of("sea[9]", 0, s) == "none"
    assert T.part_of("ea_max[2]", 0, s) == 1 and T.part_of("ea_max[5]", 0, s) == 0              # [ctx][row]: entry 5 = context 1, row 1
    assert T.part_of("bufB0[3]", 0, s) == "both" and T.part_of("eb_max1[0]", 0, s) == 1 and T.part_of("psh", 0, s) == 1
    assert T.part_of("g_row[2].g_stage.sv_", 0, s) == "none" and T.part_of("g_row[3].g_stage.sk_", 0, s) == 1 and T.part_of("g_row[1].g_stage.sk_", 0, s) == 0
    assert T.part_of("mode", 0, s) == "shared" and T.part_of("rr", 0, s) == "shared" and T.part_of("fp", 0, s) == "loopvar"
    assert T.part_of("nonsense", 0, s) is None
