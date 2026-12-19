"""Stage 4.1 T0 (docs/275): validation of the Stage 4 formal runner's classification and accounting, on RECORDED solver logs and on synthetic ones. Pure Python; no solver runs."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
import pe2_s4_formal as F, pe2_exec as X  # noqa: E402

LC = os.path.join(ROOT, "build/pe2_s4/formal/models/lc_4x4k4/smtbmc_cover.log")

def test_cover_counting_by_cell_on_the_recorded_log_of_the_erratum():
    if not os.path.exists(LC): return                               # the build directory is not versioned; the erratum quotes the lines (docs/276)
    rc, uc, st = F.cover_cells(open(LC).read()); assert len(rc) == 6 and uc == [] and st == "PASSED"

def test_cover_counting_synthetic():
    log = "Reached cover statement in step 9 at top: f.vh:1.1-1.2 ($c$1)\nReached cover statement in step 10 at top: f.vh:1.1-1.2 ($c$2)\nUnreached cover statement at top: f.vh:2.1-2.2 ($c$3)\nStatus: FAILED\n"
    rc, uc, st = F.cover_cells(log); assert rc == ["$c$1", "$c$2"] and len(uc) == 1 and st == "FAILED"
    named = "Reached cover statement in step 6 at pm_top: u_obs.c_split\nReached cover statement in step 6 at pm_top: u_obs.c_done\nStatus: PASSED\n"      # erratum E-3
    assert F.cover_cells(named)[0] == ["u_obs.c_done", "u_obs.c_split"]
    for n in ("e2_pm1_cover_4x4k4", "e2_pm2_cover_4x4k4", "s41_rel_cover_4x4k4"):       # the recorded logs of the three misclassified covers
        lg = open(os.path.join(ROOT, "results/pe2_s4/solver_logs", n + ".log")).read(); rc, uc, st = F.cover_cells(lg); assert st == "PASSED" and uc == [] and len(rc) == (6 if n.startswith("s41") else 2)
    assert F.log_status("##  Status: passed\n") == "PASS" and F.log_status("Status: FAILED") == "FAIL" and F.log_status("crash") is None

def test_classification():
    assert X.classify("PASS") == X.PASS and X.classify("FAIL") == X.DUT and X.classify("TIMEOUT") == X.TMO and X.classify("VACUOUS") == X.VAC and X.classify("ERROR") == X.INFRA
    assert X.classify("FAIL", "NEGATIVE") == X.NEG and X.classify("PASS", "NEGATIVE") == X.NEGF

def test_induction_depth_is_enforced_at_plan_time():
    assert F.check_plan_depths([dict(name="x_ind", mode="induction", depth=1)]) and not F.check_plan_depths([dict(name="x_ind", mode="induction", depth=2)])
    assert not F.check_plan_depths(F.plan()) and F.HISTORICAL_DEPTH1 == {"pm1_ind_4x4k4", "pm2_ind_4x4k4", "cb_ind"}

def test_attempt_accounting_matches_the_ledger():
    L = [json.loads(l) for l in open(os.path.join(ROOT, "results/pe2_s4/formal_ledger.jsonl"))]; b = X.Batch("pe2_s4", os.path.join(ROOT, "results/pe2_s4/formal_ledger.jsonl"), F.ALLOC)
    res = {e["name"]: e for e in L if e["event"] == "result"}; tot = {}
    for e in L:
        if e["event"] == "attempt": tot[e["allocation"]] = tot.get(e["allocation"], 0) + (res[e["name"]]["cost"] if e["name"] in res else e["limit"])
    assert all(abs(b.used(a) - v) < 1e-6 for a, v in tot.items())
    import subprocess                                               # the Stage 4 total is checked on the FIXED revision of the submission (the ledger grows in Stage 4.1)
    old = [json.loads(l) for l in subprocess.run(["git", "show", "1f3cb3d:results/pe2_s4/formal_ledger.jsonl"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()]
    ores = {e["name"]: e for e in old if e["event"] == "result"}; assert round(sum(ores[e["name"]]["cost"] for e in old if e["event"] == "attempt"), 1) == 897.3
    assert all(e["name"] in res for e in L if e["event"] == "attempt")      # no attempt without a result

def test_kept_log_is_the_checks_own_and_partial_on_timeout(tmp_path):
    """amendment 4, erratum E-4: a stale log is never kept for a later check; a killed job keeps its partial output (no solver: a shell stands in)"""
    log = str(tmp_path / "c.log"); open(log, "w").write("Status: PASSED\n")      # the stale log of an earlier check
    out, to = F.solve_kept(["sh", "-c", "echo '##   0:00:00  Checking assertions in step 0..'; echo '##   0:00:01  Checking assertions in step 1..'; sleep 30"], 1, log)
    assert to and "Status: PASSED" not in out and F.KILLED in out and F.log_status(out) is None and F.last_step(out) == "Checking assertions in step 1"
    out, to = F.solve_kept(["sh", "-c", "echo 'Status: FAILED'"], 10, log); assert not to and F.log_status(out) == "FAIL" and open(log).read() == out

def test_reformulation_supersedes_and_is_the_prerequisite():
    P = {p["name"]: p for p in F.plan()}; N = set(P)
    assert F.superseded_by_r("s41_relm_ind_4x4k4", N) and not F.superseded_by_r("s41_relm_ind_4x4k4__r2", N) and not F.superseded_by_r("s41_relm_ind_16x16k128", N)
    assert P["s41_relm_base_16x16k128"]["needs"] == ["s41_relm_ind_4x4k4__r2"] and P["e2_pm2m_base_16x16k128"]["needs"] == ["e2_pm2m_ind_4x4k4__r2"]
    assert P["s41_relm_ind_4x4k4__r2"]["needs"] == ["s41_relm_base_4x4k4__r2"]

def test_batch_order_puts_prerequisites_first():
    P = [dict(name="ind", needs=["base__r2", "lc"]), dict(name="cover", needs=[]), dict(name="base__r2", needs=["lc"])]
    assert [p["name"] for p in F.dep_order(P)] == ["base__r2", "ind", "cover"]
    Q = [p for p in F.plan() if p["allocation"] == "MA-6" and p["name"].startswith("s41_scd") and p["model"].endswith("4x4k4")]
    o = [p["name"] for p in F.dep_order(Q)]; assert o.index("s41_scd_base_4x4k4__r2") < o.index("s41_scd_ind_4x4k4")
