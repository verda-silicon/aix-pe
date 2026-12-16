"""PE-1.5 stage f: the records are consistent with their lists, thresholds and budgets (docs/76, docs/77); no run of a simulator or solver here."""
import csv, json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
sys.path[:0] = [R("tools"), ROOT]
J = lambda *p: json.load(open(R("results", "pe1_5f", *p)))
C = lambda n: list(csv.DictReader(open(R("results", "pe1_5f", n))))
I = lambda r, k: int(r.get(k) or 0)


def test_new_parameters_default_off_and_the_hint_is_gone():
    top = open(R("rtl", "matrix_subsystem_top.sv")).read()
    assert re.search(r"parameter L1OWNRB = 0\b", top) and re.search(r"parameter SARSRR = 0\b", top) and "L1URG" not in top
    assert "parameter RB = 0" in open(R("rtl", "l1", "l1_front.v")).read() and "parameter RSRR = 0" in open(R("rtl", "sys", "sys_agent.v")).read()
    assert subprocess.run(["git", "cat-file", "-e", "d9e4d31:rtl/l1/l1_own.v"], cwd=ROOT).returncode == 0      # the hint's implementation is in the history
    assert "o_urg" in subprocess.run(["git", "show", "d9e4d31:rtl/l1/l1_own.v"], cwd=ROOT, capture_output=True, text=True).stdout
    assert len(C("../pe1_5e/xe1.csv")) == 40      # and its evidence is kept


def test_the_contract_was_recorded_before_the_boundary_rtl():
    order = subprocess.run(["git", "log", "--format=%h", "--reverse", "243460c^..bb1b375"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert order[0] == "243460c" and order[-1] == "bb1b375"
    assert "RB-3" in subprocess.run(["git", "show", "243460c:docs/60_pe1_5d_ownership_contract_proposed.md"], cwd=ROOT, capture_output=True, text=True).stdout
    assert "parameter RB" not in subprocess.run(["git", "show", "243460c:rtl/l1/l1_front.v"], cwd=ROOT, capture_output=True, text=True).stdout


def test_run_lists_and_the_cap():
    import pe1_5f as F
    man = J("run_manifest.json"); L = F.lists(); n = 0
    for name in ("XF4", "XF6", "XF6B", "XF7", "XF8", "XF9"):
        rows = C(name.lower() + ".csv"); n += len(rows)
        assert [r["id"] for r in rows] == [x["id"] for x in man["lists"][name]] == [x["id"] for x in L[name]]
        assert all(r["run"] == "run" and str(r["passed"]) == "True" for r in rows), name
    assert n + len(man["development_runs_outside_the_lists"]) <= 60
    assert "ADDITIONAL" in man["thresholds"]["XF6B"] and "ADDITIONAL" in man["thresholds"]["XF9"]


def test_saturation_thresholds_as_recorded():
    x6, x6b = C("xf6.csv"), C("xf6b.csv")
    sat = [r for r in x6 if r["config"].startswith("saturating")]
    assert all(I(r, "p1_lane_asking_cycles") >= 0.8 * I(r, "cycles") for r in sat)      # T6a
    rr = [r for r in x6 if r["config"] == "saturating, round_robin"]
    assert max(I(r, "p1_write_lane_wait_max") for r in rr) == 4      # T6b as written is NOT met, and the record says so
    assert all(max(I(r, f"p{p}_{d}_channel_wait_max") for p in (0, 1) for d in ("read", "write")) <= 3 for r in x6b if r["config"].endswith("round_robin"))      # the channel-level bound
    assert all(I(r, "p0_write_channel_wait_max") > 3 for r in x6b if r["config"].endswith("system_first"))      # static levels: no bound


def test_denial_and_retry_thresholds():
    for r in C("xf7.csv"):
        assert I(r, "sa_external_requests") == I(r, "sa_data_operations_ok")      # T7c
        assert I(r, "sa_denied_operations") == I(r, "sa_denied_then_ok")          # T7d
        assert (I(r, "sa_denied") > 0) == ("eager" in r["config"])                # T7a


def test_boundary_records():
    p = J("protocol", "protocol.json"); assert p["passed"] == p["runs"] == 60 and all(r["cpp_equals_sv"] for r in p["rows"])
    b = J("protocol", "seeded_bugs_boundary.json"); assert b["bugs"] == 4 and b["detected"] == 2      # two are not detectable in simulation: stated in docs/78
    d = {r["name"]: r for r in J("synthesis_depth.json")["rows"]}
    rc, rb = d["port_r8_rc"], d["port_r8_rc_rb"]
    assert rc["depth_two_input_levels"] - rb["depth_two_input_levels"] < 15      # the pre-stated condition is not met: the boundary is not proposed
    assert rb["depth_by_path"]["request -> registers"] < rc["depth_by_path"]["request -> registers"]
    assert "EXPLORATORY" in J("synthesis_exploratory_rb_pr.json")["evidence"]


def test_formal_budget_and_records():
    led = [json.loads(l) for l in open(R("results", "pe1_5f", "formal", "ledger.jsonl")) if l.strip()]
    assert sum(e["seconds"] for e in led) < 24 * 3600 and all(e["budget"] <= 3600 for e in led) and not any(e["result"] == "TIMEOUT" for e in led)
    timed_out = ("own_l1_1r1w", "own_l1_1rw_latency_2", "own_l1_l1_reset", "agent_progress_within_7", "agent_progress_within_8")
    assert not any(e["check"] in timed_out for e in led)      # none of the five timed-out checks was run again
    rb = J("formal", "rb.json"); assert all(r["as_planned"] for r in rb["rows"]) and sum(1 for r in rb["rows"] if r["result_class"].startswith("INDUCTIVE")) == 4
    assert all(r["result_class"].startswith("EXPECTED COUNTEREXAMPLE") for r in J("formal", "rbbugs.json")["rows"])
    pg = {r["name"]: r["result_class"] for r in J("formal", "prog.json")["rows"]}
    assert pg["prog_lemmas_round_robin"].startswith("INDUCTIVE") and pg["prog_fixed_order_starves_a_finished_operation"].startswith("EXPECTED COUNTEREXAMPLE")
    assert all(r["result_class"].startswith("NOT ESTABLISHED") for r in J("formal", "decomp.json")["rows"])      # the decomposition attempt is reported as it came out
    rev = J("formal", "revisions.json")["groups"]
    assert all(v["files_equal_to_the_working_tree"] for v in rev.values()), [g for g, v in rev.items() if not v["files_equal_to_the_working_tree"]]


def test_model_is_not_refitted():
    out = subprocess.run(["git", "diff", "--stat", "df7ac65", "HEAD", "--", "model/cycle/sched.py"], cwd=ROOT, capture_output=True, text=True).stdout
    assert out.strip() == ""
    src = open(R("model", "cycle", "sched_e.py")).read()
    assert "AGENT_ISSUE = 2" in src and "DIAGNOSTIC VARIANT, NOT ADOPTED" in src
    m = C("model.csv")
    assert all(abs(float(r["model_error"])) <= 0.1 for r in m if r["validated_domain"] == "in") and all(abs(float(r["model_error"])) > 0.1 for r in m if r["validated_domain"] == "OUT")
    assert all(abs(float(r["diagnostic_error"])) <= 0.02 for r in m)


def test_agent_and_off_records():
    u = J("agent_unit.json"); assert u["passed"] == u["runs"] == 240
    o = J("off.json"); assert o["differences"] == [] and all(v["identical_records"] == v["listed"] for v in o["sets"].values())
    assert os.path.exists(R("results", "pe1_5d1", "formal", "UNLEDGERED_DEVELOPMENT_RUNS.md"))


def test_report_is_up_to_date():
    r = subprocess.run([sys.executable, R("tools", "pe1_5f_report.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
