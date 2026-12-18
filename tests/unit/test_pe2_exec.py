"""Self-tests of the shared fail-fast execution policy tools/pe2_exec.py (docs/230 section 3; docs/231). Pure Python and MOCK PROCESSES only (a python child that exits,
prints or sleeps): no project simulation, synthesis, elaboration or solver job is started by this file."""
import json, os, re, subprocess, sys, pytest
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
import pe2_exec as X
from formal import solver as SOLVER
ALLOC = {"A": dict(total=300, per_job=100), "B": dict(total=50, per_job=50)}


def mock(tmp, name, code, timeout=20):
    """a job whose execute starts ONE mock process; the marker file proves whether a process was started for the job"""
    def execute(ctx):
        open(os.path.join(tmp, name + ".started"), "w").write("1")
        try:
            r = SOLVER.run([sys.executable, "-c", code], timeout)
        except subprocess.TimeoutExpired:
            return "TIMEOUT", timeout, {}
        if r.returncode:
            raise X.Infra(f"mock tool exited {r.returncode}: {r.stderr[-200:]}")
        return ("PASS" if "Status: passed" in r.stdout else "FAIL" if "Status: failed" in r.stdout else "ERROR"), 1.5, dict(detail=r.stdout.strip())
    return execute


OK, BAD, CRASH, GARBAGE = "print('Status: passed')", "print('Status: failed')", "import sys; sys.exit(3)", "print('segmentation fault')"
def job(tmp, name, code, alloc="A", limit=10, **kw): kw.setdefault("needs", []); return dict(name=name, allocation=alloc, limit=limit, kind="formal", execute=mock(tmp, name, code, kw.pop("timeout", 20)), **kw)
def batch(tmp, stage="mock"): return X.Batch(stage, os.path.join(tmp, "ledger.jsonl"), ALLOC)
def started(tmp): return sorted(f[:-8] for f in os.listdir(tmp) if f.endswith(".started"))
def quiet(*a): pass


def test_an_infrastructure_failure_stops_the_whole_batch_at_once(tmp_path):
    t = str(tmp_path); b = batch(t)
    out = b.run([job(t, "j1", OK), job(t, "j2", CRASH), job(t, "j3", OK), job(t, "j4", OK, alloc="B"), job(t, "j5", OK)], log=quiet)
    assert out == dict(j1=X.PASS, j2=X.INFRA, j3=X.NOT_RUN, j4=X.NOT_RUN, j5=X.NOT_RUN) and started(t) == ["j1", "j2"]                # no process for anything after the failure
    L = b.lines(); assert [e["event"] for e in L] == ["preflight", "attempt", "result", "attempt", "result", "batch_stopped", "not_run", "not_run", "not_run"]
    assert all("batch stopped at j2" in e["reason"] for e in L if e["event"] == "not_run")


def test_the_43_run_defect_one_broken_prerequisite_costs_one_attempt_not_43(tmp_path):
    t = str(tmp_path); b = batch(t); calls = []
    def broken_build():                                             # the Stage 3 case: one shared verification source that does not compile
        calls.append(1); raise X.Infra("verilator: %Error: engr_mon.vh:12: syntax error")
    jobs = [dict(job(t, f"run{i}", OK, limit=1), prepare=broken_build) for i in range(43)]
    out = b.run(jobs, log=quiet)
    assert list(out.values()) == [X.INFRA] + [X.NOT_RUN] * 42 and len(calls) == 1 and started(t) == []
    acc = b.accounting()["A"]; assert acc["attempts"] == 1 and acc["by_class"] == {X.INFRA: 1} and len(acc["not_run"]) == 42 and acc["used"] == 0


def test_garbage_output_and_runner_exceptions_are_infrastructure_never_a_verdict(tmp_path):
    t = str(tmp_path); b = batch(t)
    assert b.run([job(t, "g", GARBAGE), job(t, "after", OK)], log=quiet) == dict(g=X.INFRA, after=X.NOT_RUN)
    b2 = X.Batch("mock", os.path.join(t, "l2.jsonl"), ALLOC)
    def boom(ctx): raise KeyError("config_label")
    assert b2.run([dict(name="x", allocation="A", limit=1, needs=[], execute=boom), job(t, "y", OK)], log=quiet) == dict(x=X.INFRA, y=X.NOT_RUN)
    assert "KeyError" in b2.results()["x"]["data"]["error"] and "y" not in started(t)


def test_a_dut_failure_stops_its_dependents_only_also_inside_its_allocation(tmp_path):
    t = str(tmp_path); b = batch(t)
    out = b.run([job(t, "base", BAD), job(t, "step", OK, needs=["base"]), job(t, "same_alloc", OK), job(t, "other", OK, alloc="B"), job(t, "dep_other", OK, alloc="B", needs=["step"])], log=quiet)
    assert out == dict(base=X.DUT, step=X.NOT_RUN, same_alloc=X.PASS, other=X.PASS, dep_other=X.NOT_RUN) and started(t) == ["base", "other", "same_alloc"]      # policy 2: the independent job of the SAME allocation runs
    r = {e["name"]: e for e in b.lines() if e["event"] == "not_run"}
    assert "prerequisite not established: base (DUT_FAILURE)" in r["step"]["reason"] and "prerequisite not established: step (NOT_RUN)" in r["dep_other"]["reason"] and {v["reason_class"] for v in r.values()} == {"PREREQUISITE"}
    fin = [e for e in b.lines() if e["event"] == "attempt_final"]; assert len(fin) == 1 and fin[0]["dependents_not_run"] == ["dep_other", "step"] and not [e for e in b.lines() if e["event"] in ("allocation_stopped", "batch_stopped")]
    assert b.results()["base"]["class"] == X.DUT != X.INFRA                                                   # a verdict against the design is never recorded as infrastructure


def test_expected_negative_controls_are_their_own_class(tmp_path):
    t = str(tmp_path); b = batch(t)
    out = b.run([job(t, "canary", BAD, expect="NEGATIVE"), job(t, "next", OK), job(t, "blind", OK, expect="NEGATIVE"), job(t, "never", OK)], log=quiet)
    assert out == dict(canary=X.NEG, next=X.PASS, blind=X.NEGF, never=X.NOT_RUN)                               # a control that is not found proves the harness blind: the batch stops
    assert X.classify("FAIL") == X.DUT and X.classify("FAIL", "NEGATIVE") == X.NEG and X.classify("PASS", "NEGATIVE") == X.NEGF and X.classify("VACUOUS") == X.VAC and X.classify("VACUOUS", "NEGATIVE") == X.VAC
    assert X.classify("TIMEOUT", "NEGATIVE") == X.TMO and X.classify("ERROR") == X.INFRA and X.classify("AUDIT FAILED") == X.INFRA and X.classify("REFUSED: CONFIGURATION") == X.INFRA


def test_a_timeout_is_final_ends_only_its_own_process_and_is_never_started_again(tmp_path):
    t = str(tmp_path); b = batch(t)
    out = b.run([job(t, "slow", "import time; time.sleep(30)", limit=1, timeout=1), job(t, "same", OK), job(t, "other", OK, alloc="B")], log=quiet)
    assert out == dict(slow=X.TMO, same=X.PASS, other=X.PASS) and b.used("A") == 2.5                           # policy 2: a timeout does not stop the independent job of its allocation
    again = b.run([job(t, "slow", OK)], log=quiet)                                                             # no retry: the name is refused at preflight and nothing is started
    assert again == dict(slow=X.NOT_RUN) and b.lines()[-2]["event"] == "preflight" and "never started again" in b.lines()[-2]["findings"][0]
    assert [e["name"] for e in b.lines() if e["event"] == "attempt"].count("slow") == 1 and not hasattr(X.Batch, "retry") and not hasattr(X, "retry")


def test_preflight_refuses_the_whole_batch_before_anything_starts(tmp_path):
    t = str(tmp_path); b = batch(t)
    def tools(): return ["yosys-smtbmc: absent"]
    assert b.run([job(t, "a", OK), job(t, "b", OK)], checks=[tools], log=quiet) == dict(a=X.NOT_RUN, b=X.NOT_RUN) and started(t) == [] and b.started() == []
    def raising(): raise OSError("cannot read the candidate file")
    assert "raised OSError" in b.preflight([job(t, "a", OK)], [raising])[0]
    f = b.preflight([job(t, "a", OK), job(t, "a", OK), job(t, "big", OK, limit=101), job(t, "u", OK, alloc="Z"), job(t, "d", OK, needs=["nowhere"]), job(t, "e", OK, expect="MAYBE")])
    for want in ("named twice", "limit 101 outside", "unknown allocation 'Z'", "prerequisite nowhere", "expect must be"): assert any(want in x for x in f), want
    assert b.started() == []


def test_allocations_are_separate_non_transferable_and_charged_in_full_for_a_dead_attempt(tmp_path):
    t = str(tmp_path); b = batch(t)
    out = b.run([job(t, "b1", OK, alloc="B", limit=30), job(t, "b2", OK, alloc="B", limit=30), job(t, "a1", OK, limit=100)], log=quiet)                # B: 1.5 used + 30 fits; A untouched by B
    assert out == dict(b1=X.PASS, b2=X.PASS, a1=X.PASS) and b.used("B") == 3.0
    out = b.run([job(t, "b3", OK, alloc="B", limit=48), job(t, "a2", OK)], log=quiet)                         # 3.0 + 48 > 50: not started although A has 298.5 left
    assert out == dict(b3=X.NOT_RUN, a2=X.PASS) and "b3" not in started(t) and "used 3.0 + limit 48 > 50" in [e for e in b.lines() if e["event"] == "not_run"][-1]["reason"]
    open(b.path, "a").write(json.dumps(dict(event="attempt", n=99, name="died", allocation="B", limit=40, time="-")) + "\n")                              # an attempt with no result: the process died
    assert b.used("B") == 43.0 and b.accounting()["B"]["by_class"] == {X.PASS: 2, "INCOMPLETE": 1}


def test_complete_attempt_accounting(tmp_path):
    t = str(tmp_path); b = batch(t)
    b.run([job(t, "p", OK), job(t, "c", BAD, expect="NEGATIVE"), job(t, "f", BAD), job(t, "n", OK), job(t, "q", OK, alloc="B"), job(t, "i", CRASH, alloc="B"), job(t, "z", OK, alloc="B")], log=quiet)
    acc = b.accounting(); L = b.lines()
    assert acc["A"]["attempts"] == 4 and acc["A"]["by_class"] == {X.PASS: 2, X.NEG: 1, X.DUT: 1} and acc["A"]["not_run"] == [] and acc["A"]["used"] == 6.0
    assert acc["B"]["attempts"] == 2 and acc["B"]["by_class"] == {X.PASS: 1, X.INFRA: 1} and acc["B"]["not_run"] == ["z"]
    att = [e["name"] for e in L if e["event"] == "attempt"]; res = [e["name"] for e in L if e["event"] == "result"]; nr = [e["name"] for e in L if e["event"] == "not_run"]
    assert att == res == started(t) or sorted(att) == sorted(res) == started(t)
    assert sorted(att + nr) == sorted("pcfnqiz") and nr == ["z"] and not set(att) & set(nr)                                    # every job is exactly one of: attempted (with a result), not run (with a reason)
    for e in L:
        if e["event"] == "attempt": assert L[e["n"] + 1]["event"] == "result" and L[e["n"] + 1]["name"] == e["name"]                                       # the attempt line precedes its result
    assert [e["n"] for e in L] == list(range(len(L)))


def test_the_closed_stage_3_runners_start_nothing(monkeypatch):
    import pe2_s3, pe2_s3_formal, pe2_s3_synth
    def forbidden(*a, **k): raise AssertionError("a process was started by a closed runner")
    monkeypatch.setattr(subprocess, "run", forbidden); monkeypatch.setattr(subprocess, "Popen", forbidden)
    for call in (lambda: pe2_s3.sim(["h1_two_tiles"]), lambda: pe2_s3.sim(["h1_two_tiles"], retry=True), lambda: pe2_s3_formal.run(["f2_jd_row62_ind_64x64k128"]),
                 lambda: pe2_s3_formal.run(["f4_ind_4x4k4"], retry=True), lambda: pe2_s3_synth.run(["y_mx_stream_w48"])):
        with pytest.raises(X.Closed, match="CLOSED"): call()
    with pytest.raises(X.Closed): X.Batch("pe2_s3", "/nonexistent/ledger.jsonl", ALLOC)
    assert X.CLOSED.keys() == {"pe2_s3", "pe2_s3c", "pe2_s3f"}
    for st in ("pe2_s3c", "pe2_s3f"):
        with pytest.raises(X.Closed): X.Batch(st, "/nonexistent/ledger.jsonl", ALLOC)


def test_every_module_level_name_the_runners_use_is_defined():
    """static preflight of the runners themselves: a name used and never defined (the S3-A6 edit left three definitions inside a comment, docs/232) is found without running anything"""
    import ast, builtins, importlib
    for mod in ("pe2_s3", "pe2_s3_formal", "pe2_s3_synth", "pe2_s3_directed", "pe2_s3c", "pe2_s3f", "pe2_exec"):
        m = importlib.import_module(mod); tree = ast.parse(open(m.__file__).read()); W = list(ast.walk(tree))
        used = {n.id for n in W if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        bound = {n.id for n in W if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)} | {n.name for n in W if isinstance(n, (ast.FunctionDef, ast.ClassDef))} | {n.name for n in W if isinstance(n, ast.ExceptHandler) and n.name}
        bound |= {a.arg for n in W if isinstance(n, (ast.FunctionDef, ast.Lambda)) for a in n.args.args + n.args.kwonlyargs + [x for x in (n.args.vararg, n.args.kwarg) if x]}
        bound |= {(a.asname or a.name).split(".")[0] for n in W if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        assert sorted(x for x in used if x not in bound and not hasattr(builtins, x) and not hasattr(m, x)) == [], mod


def test_the_closure_runner_goes_through_the_policy_and_has_no_retry():
    import pe2_s3c as C
    src = open(C.__file__).read(); assert "X.Batch(STAGE" in src and "retry" not in src.replace("There is no retry entry", "") and "subprocess.run([\"yosys" not in src
    P = C.plan(); assert [p["name"] for p in P if p["allocation"] == "A8"] == ["f2_jd_row62_ind_64x64k128", "f2_jd_row63_base_64x64k128", "f2_jd_row63_ind_64x64k128"]
    for a, (tot, per) in dict(A8=(300, 100), RC=(1800, 300), IF=(600, 300)).items():
        L = [p["limit"] for p in P if p["allocation"] == a]; assert C.ALLOC[a] == dict(total=tot, per_job=per) and max(L) <= per and sum(L) <= tot
    assert sum(v["total"] for v in C.ALLOC.values()) == 2700 and all(not p["essential"] for p in P if p["allocation"] == "IF") and all(p["essential"] for p in P if p["allocation"] != "IF")
    names = {p["name"] for p in P}; assert all(set(p.get("needs", [])) <= names for p in P)
    assert json.load(open(os.path.join(ROOT, "results/pe2_s3c/plan.json")))["checks"] == P


def test_expected_property_counts_follow_from_the_property_text():
    """elaboration-free: the counts the runner audits are those of the harness text"""
    import pe2_s3c as C
    rd = lambda p: open(os.path.join(ROOT, p)).read(); life = rd("formal/pe2_s3c/life_list.vh"); pr = rd("formal/pe2_s3c/engr_props_c.vh")
    nlife = len(re.findall(r"^\s*(?:if \(\$past\(!rst_n\)\) begin )?`S3C_K \(", life, re.M)); assert nlife == 14
    sec = lambda a: pr[pr.index("`ifdef " + a):pr.index("`endif", pr.index("`ifdef " + a) if a != "S3C_IX" and a != "S3C_LG" else pr.index("cover", pr.index("`ifdef " + a)))]
    cnt = lambda s, w: len(re.findall(r"(?<![`\w])" + w + r" \(", s))
    ix, lg, lf = sec("S3C_IX"), sec("S3C_LG"), sec("S3C_LIFE")
    assert C.MODELS["life"][4] == dict(asserts=2 * nlife, assumes=3, covers=2 * cnt(lf, "cover") // 2) and cnt(lf, "cover") == 6
    assert cnt(ix, "assert") == 11 and C.MODELS["ix"][4] == dict(asserts=2 * 10, assumes=3 + 2 + 2 * nlife, covers=4) and C.MODELS["ix_canary"][4]["asserts"] == 21 and C.MODELS["ix"][6] == 2 * nlife
    assert cnt(lg, "assert") == 3 and C.MODELS["lg"][4] == dict(asserts=4, assumes=5, covers=4) and C.MODELS["lg_canary"][4]["asserts"] == 5
    s1 = rd("formal/pe2_s3/engr_s1_inst.vh"); body = s1[s1.index("always @(posedge clk) if (rst_n) begin\n    g_onehot"):]
    assert len(re.findall(r"^\s+g_\w+:\s+assert", body, re.M)) == 16 and len(re.findall(r"^\s+assert \(", body, re.M)) == 10 and "v_sq: assert (sq == 4'b0000);" in rd("formal/pe2_s3c/engr_s1c_inst.vh")
    assert C.MODELS["s1_4"][4] == dict(asserts=16 + 2 * 10 + 1, assumes=4, covers=3) and C.MODELS["s1_4_canary"][4]["asserts"] == 38 and C.MODELS["s1_64"][3] == ["conflict", "chk_ok"]


# ---------------------------------------------------------------- policy 2 (docs/243 section 3; docs/244): dependency-aware stopping
def test_the_case_of_2026_12_18_a_timeout_no_longer_costs_the_independent_obligation(tmp_path):
    """allocation B of docs/239 as it was: two independent obligations in ONE allocation; the first one's step times out"""
    t = str(tmp_path); b = X.Batch("mock", os.path.join(t, "ledger.jsonl"), {"B": dict(total=1200, per_job=300)})
    jobs = [job(t, "fl_base", OK, "B", 60), job(t, "fl_ind", "import time; time.sleep(30)", "B", 1, timeout=1, needs=["fl_base"]), job(t, "ss_base", OK, "B", 60), job(t, "ss_ind", OK, "B", 240, needs=["ss_base"]),
            job(t, "ss_cover", OK, "B", 100), job(t, "ss_canary", BAD, "B", 100, expect="NEGATIVE"), job(t, "fl_after", OK, "B", 100, needs=["fl_ind"]), job(t, "fl_after2", OK, "B", 100, needs=["fl_after"])]
    out = b.run(jobs, log=quiet)
    assert out == dict(fl_base=X.PASS, fl_ind=X.TMO, ss_base=X.PASS, ss_ind=X.PASS, ss_cover=X.PASS, ss_canary=X.NEG, fl_after=X.NOT_RUN, fl_after2=X.NOT_RUN)
    assert started(t) == ["fl_base", "fl_ind", "ss_base", "ss_canary", "ss_cover", "ss_ind"]                    # no process for what depends on the timed-out step, directly or transitively
    fin = [e for e in b.lines() if e["event"] == "attempt_final"][0]; assert fin["class"] == X.TMO and fin["dependents_not_run"] == ["fl_after", "fl_after2"]
    assert b.run([job(t, "fl_ind", OK, "B", 1)], log=quiet) == dict(fl_ind=X.NOT_RUN)                           # and still no retry


def test_infrastructure_failure_and_failed_negative_control_still_stop_everything(tmp_path):
    for bad, cls, kw in ((CRASH, X.INFRA, {}), (GARBAGE, X.INFRA, {}), (OK, X.NEGF, dict(expect="NEGATIVE"))):
        d = os.path.join(str(tmp_path), cls + str(len(os.listdir(str(tmp_path))))); os.makedirs(d); b = batch(d)
        out = b.run([job(d, "a", OK), job(d, "x", bad, **kw), job(d, "independent", OK), job(d, "other_alloc", OK, alloc="B")], log=quiet)
        assert out == dict(a=X.PASS, x=cls, independent=X.NOT_RUN, other_alloc=X.NOT_RUN) and started(d) == ["a", "x"]
        assert {e["reason_class"] for e in b.lines() if e["event"] == "not_run"} == {"BATCH_STOPPED"}


def test_a_shared_prerequisite_that_fails_stops_every_job_that_shares_it(tmp_path):
    t = str(tmp_path); b = batch(t)
    out = b.run([job(t, "model_base", BAD), job(t, "u1", OK, needs=["model_base"]), job(t, "u2", OK, needs=["model_base"]), job(t, "u3", OK, needs=["u1", "u2"]), job(t, "free", OK)], log=quiet)
    assert out == dict(model_base=X.DUT, u1=X.NOT_RUN, u2=X.NOT_RUN, u3=X.NOT_RUN, free=X.PASS) and started(t) == ["free", "model_base"]


def test_budget_exhaustion_is_its_own_reason_and_does_not_stop_a_job_that_fits(tmp_path):
    t = str(tmp_path); b = batch(t)                                                                             # allocation B: 50 in total
    out = b.run([job(t, "b1", OK, "B", 40), job(t, "big", OK, "B", 49), job(t, "after_big", OK, "B", 5, needs=["big"]), job(t, "small", OK, "B", 5), job(t, "a", OK, "A", 100)], log=quiet)
    assert out == dict(b1=X.PASS, big=X.NOT_RUN, after_big=X.NOT_RUN, small=X.PASS, a=X.PASS) and "big" not in started(t)
    r = {e["name"]: e["reason_class"] for e in b.lines() if e["event"] == "not_run"}; assert r == dict(big="BUDGET_EXHAUSTED", after_big="PREREQUISITE") and b.used("B") == 3.0 and b.used("A") == 1.5


def test_dependencies_must_be_explicit_and_the_six_outcomes_are_distinct(tmp_path):
    t = str(tmp_path); b = batch(t); j = job(t, "nodeps", OK); del j["needs"]
    assert b.run([j, job(t, "ok", OK)], log=quiet) == dict(nodeps=X.NOT_RUN, ok=X.NOT_RUN) and started(t) == [] and "no explicit `needs`" in b.lines()[0]["findings"][0]
    assert {e["reason_class"] for e in b.lines() if e["event"] == "not_run"} == {"PREFLIGHT_REFUSED"}
    six = [X.classify("TIMEOUT"), X.classify("ERROR"), X.classify("FAIL"), X.classify("PASS", "NEGATIVE"), X.classify("FAIL", "NEGATIVE")]
    assert six == [X.TMO, X.INFRA, X.DUT, X.NEGF, X.NEG] and len(set(six + ["BUDGET_EXHAUSTED"])) == 6       # timeout; infrastructure; DUT or property; failed control; expected control; budget exhaustion
    assert "dependency-aware" in X.POLICY and not hasattr(X.Batch, "retry") and "retry" not in [n for n in dir(X) if not n.startswith("_")]


def test_unreached_cover_stops_the_batch_and_established_results_satisfy_needs_also_from_an_earlier_batch(tmp_path):
    t = str(tmp_path); b = batch(t)
    def vac(ctx): return "VACUOUS", 2.0, dict(detail="cover not reached")
    out = b.run([job(t, "canary", BAD, expect="NEGATIVE"), job(t, "after_canary", OK, needs=["canary"]), dict(name="cover", allocation="A", limit=5, needs=[], execute=vac), job(t, "later", OK)], log=quiet)
    assert out == dict(canary=X.NEG, after_canary=X.PASS, cover=X.VAC, later=X.NOT_RUN) and b.used("A") == 5.0      # an expected negative control counts as established for its dependent; an unreached cover stops the batch and keeps its cost
    b2 = batch(t); assert b2.run([job(t, "next_batch", OK, needs=["after_canary"])], log=quiet) == dict(next_batch=X.PASS)                      # a prerequisite established in an EARLIER batch of the same ledger
    out = b2.run([job(t, "wants_cover", OK, needs=["cover"]), job(t, "free", OK)], log=quiet)                                                 # a prerequisite that FAILED in an earlier batch: preflight refuses the new batch; nothing starts
    assert out == dict(wants_cover=X.NOT_RUN, free=X.NOT_RUN) and "wants_cover" not in started(t) and "free" not in started(t)
    f = b2.preflight([job(t, "d", OK, needs=["p"]), job(t, "p", OK)]); assert any("prerequisite p is neither earlier in the batch" in x for x in f)   # a dependent listed before its prerequisite is refused
