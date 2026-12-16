"""PE-1.5 stage f.2: the records are consistent with their lists, thresholds and budgets (docs/80, docs/81); no run of a simulator or solver here."""
import csv, json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
sys.path[:0] = [R("tools"), ROOT]
J = lambda *p: json.load(open(R("results", "pe1_5f2", *p)))
C = lambda n: list(csv.DictReader(open(R("results", "pe1_5f2", n))))


def test_defaults_are_unchanged_and_latency_4_is_supported():
    top = open(R("rtl", "matrix_subsystem_top.sv")).read()
    for p in ("L1CFGV", "L1OWN", "L1OWNRC", "L1OWNPR", "L1OWNRB", "SARSRR", "SYSA"):
        assert re.search(rf"parameter {p} = 0\b", top), p
    assert re.search(r"parameter L1RLAT = 1\b", top) and "RLAT > 4" in open(R("rtl", "l1", "l1_guard.v")).read() and "q4" in open(R("rtl", "l1", "l1_bank.v")).read()
    assert subprocess.run(["git", "diff", "--stat", "df7ac65", "HEAD", "--", "model/cycle/sched.py"], cwd=ROOT, capture_output=True, text=True).stdout.strip() == ""      # V1 is frozen


def test_plan_before_execution():
    order = subprocess.run(["git", "log", "--format=%h", "--reverse", "5896cb1^..ae2210c"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert order[0] == "5896cb1" and order[-1] == "ae2210c"
    assert "q4" not in subprocess.run(["git", "show", "5896cb1:rtl/l1/l1_bank.v"], cwd=ROOT, capture_output=True, text=True).stdout


def test_run_lists_and_budget():
    import pe1_5f2 as F
    man = J("run_manifest.json"); L = F.lists(); n = 0
    for name in ("XG1", "XG2", "XG3", "XG4"):
        rows = C(name.lower() + ".csv"); n += len(rows)
        assert [r["id"] for r in rows] == [x["id"] for x in man["lists"][name]] == [x["id"] for x in L[name]] and len(rows) <= man["budget"][name]
        assert all(r["run"] == "run" and r["passed"] == "True" for r in rows), name
        assert all(int(r["l0_reference_wrong"] or 0) == 0 and int(r["l1_reference_wrong"] or 0) == 0 and int(r["proto_violations"] or 0) == 0 for r in rows)
    assert n + len(man["development_runs_outside_the_lists"]) <= 180
    assert all(x["hw"]["SARSRR"] == 1 and x["hw"]["L1OWNRC"] == 1 and x["hw"]["L1OWNRB"] == 0 for v in L.values() for x in v)      # the candidate of docs/80


def test_latency_1_and_2_are_their_records():
    a = json.load(open(R("results", "pe1_4_closure", "l1_unit_v2.json"))); b = J("l1_unit_v2.json")
    ka = {(r["point"], r["seed"]): r for r in a["rows"]}; kb = {(r["point"], r["seed"]): r for r in b["rows"]}
    assert all(json.dumps(ka[k], sort_keys=True) == json.dumps(kb[k], sort_keys=True) for k in ka) and b["passed"] == b["runs"] == 132
    o = J("off.json"); assert o["differences"] == [] and all(v["identical_records"] == v["listed"] for v in o["sets"].values())


def test_l1org_1_is_cycle_identical_in_every_matched_pair():
    ref = {(r["base"], r["config"], r["external"]): r["cycles"] for r in C("xg1.csv") + [r for r in C("xg2.csv") if not r["id"].endswith("__ideal_agent")]}
    x3 = C("xg3.csv")
    assert all(r["cycles"] == ref[(r["base"], r["config"].replace("+org1", ""), r["external"])] for r in x3) and len(x3) == 18


def test_model_v2_holdout_as_pre_registered():
    m = [r for r in C("model.csv") if r["role"] == "HOLDOUT"]
    assert len(m) == 32 and all(abs(float(r["v2_error"])) <= 0.10 for r in m) and sum(1 for r in m if abs(float(r["v1_error"])) > 0.10) == 21
    src = open(R("model", "cycle", "sched_v2.py")).read(); assert 'VERSION = "v2-proposed"' in src and "from model.cycle import sched as SC" in src


def test_protocol_and_boundary_bugs():
    p = J("protocol", "protocol.json"); assert p["passed"] == p["runs"] == 107 and all(r["cpp_equals_sv"] for r in p["rows"])
    b = {r["bug"]: bool(r["scenarios_that_fail"]) for r in J("protocol", "seeded_bugs_boundary.json")["rows"]}
    assert b["commit_without_the_equality"] and not b["write_token_not_registered"]      # the stale-commit bug is now detected in simulation; the other stays undetected, as stated


def test_path_attribution_records():
    assert J("paths_l1_wb64.json")["completed"] and J("paths_subsystem_8x8.json")["completed"] and not J("paths_subsystem_64x64.json")["completed"]      # the 64 x 64 attempt is reported as it ended
    g = J("paths_subsystem_8x8.json")["crossing_groups"][0]; assert g["start"].startswith("ff: ") and g["fan_out_of_the_start"] > 0


def test_formal_budget_and_statuses():
    led = [json.loads(l) for l in open(R("results", "pe1_5f2", "formal", "ledger.jsonl")) if l.strip()]
    assert sum(e["seconds"] for e in led) < 36 * 3600 and all(e["budget"] <= 3600 for e in led) and not any(e["result"] == "TIMEOUT" for e in led)
    timed_out = ("own_l1_1r1w", "own_l1_1rw_latency_2", "own_l1_l1_reset", "agent_progress_within_7", "agent_progress_within_8")
    assert not any(e["check"] in timed_out for e in led)
    s = {r["name"]: r for r in J("formal", "safety.json")["rows"]}
    assert all(s[n]["result_class"].startswith("INDUCTIVE") for n in ("s1_write_lane_ownership_2_lanes", "s1_write_lane_ownership_4_lanes", "align_writes_2_ports", "s3_interconnect_grants_1r1w_latency_1", "s2_read_lane_ownership_latency_2"))
    assert all(s[n]["result_class"].startswith("NOT ESTABLISHED") for n in ("align_reads_attempt", "s2c_request_on_the_lanes_is_counted_k1"))      # reported as they came out
    assert all(r["bmc"] == "PASS" and r["induction"] == "PASS" for r in J("formal", "progress.json")["rows"])
    assert os.path.exists(R("results", "pe1_5f2", "formal", "safety_first_run_incomplete_flush_invariant.json"))
    import yaml
    # the obligation list AS IT WAS at the end of stage f.2 (the list is a living file: stage f.3 rewrote OB-2, OB-3, OB-7, OB-8 and OB-10 on its own records)
    at_f2 = subprocess.run(["git", "show", "945b0d3:spec/pe1_5/proof_obligations.yaml"], cwd=R(), capture_output=True, text=True).stdout
    ob = {o["id"]: o["status"] for o in yaml.safe_load(at_f2)["obligations"]}
    assert ob["OB-2"] == "ESTABLISHED-COMPOSED" and ob["OB-3"] == "NOT ESTABLISHED"


def test_reports_are_up_to_date():
    for t in ("pe1_5f2_report.py", "pe1_5_obligations.py"):
        r = subprocess.run([sys.executable, R("tools", t), "--check"], capture_output=True, text=True)
        assert r.returncode == 0, t + r.stdout
