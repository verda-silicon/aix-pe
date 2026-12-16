"""PE-1.5 refinement d.1 and stage e: the records are consistent with their lists and with the rules of docs/69 (no run of a simulator or solver here)."""
import csv, json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
sys.path[:0] = [R("tools"), ROOT]
J = lambda *p: json.load(open(R("results", *p)))
C = lambda *p: list(csv.DictReader(open(R("results", *p))))


def test_the_new_parameters_default_to_the_reference():
    top = open(R("rtl", "matrix_subsystem_top.sv")).read()
    for p in ("L1OWNPR", "L1OWNRC", "SYSA"):
        assert re.search(rf"parameter {p} = 0\b", top), p
    assert "L1URG" not in top and "o_urg" not in open(R("rtl", "l1", "l1_own.v")).read()      # the hint was removed in stage f (docs/76); its implementation is commit d9e4d31
    import gen_params as GP
    assert "L1OWNRC" not in GP.load(R("config", "pe14c_dev.yaml"))["rtl"]      # not filled into a historical configuration


def test_the_closed_record_of_stage_d_is_untouched():
    out = subprocess.run(["git", "diff", "--stat", "df7ac65", "HEAD", "--", "results/pe1_5d"], cwd=ROOT, capture_output=True, text=True).stdout
    assert out.strip() == "", out
    led = [json.loads(l) for l in open(R("results", "pe1_5d", "formal", "ledger.jsonl")) if l.strip()]
    assert sum(1 for e in led if e["result"] == "TIMEOUT") == 3      # the three timeout records are preserved


def test_the_frozen_model_and_the_arbiters_are_unchanged():
    out = subprocess.run(["git", "diff", "--stat", "df7ac65", "HEAD", "--", "model/cycle/sched.py"], cwd=ROOT, capture_output=True, text=True).stdout
    assert out.strip() == ""
    out = subprocess.run(["git", "diff", "--stat", "pe1_4-closure", "HEAD", "--", "rtl/l1/l1_arb4.v", "rtl/memory/l0_rarb.v"], cwd=ROOT, capture_output=True, text=True).stdout
    assert out.strip() == ""      # the bounds of PE-1.4 that docs/74 cites are on these files
    out = subprocess.run(["git", "diff", "--stat", "pe1_4-closure", "d9e4d31", "--", "rtl/l1/l1_xbar.v"], cwd=ROOT, capture_output=True, text=True).stdout
    assert out.strip() == ""      # the interconnect was the tag's through stage e (and f). Stage f.2 changed ONE line of it, the legal range of RLAT:
    out = subprocess.run(["git", "diff", "--numstat", "pe1_4-closure", "HEAD", "--", "rtl/l1/l1_xbar.v"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert out[:2] == ["1", "1"]


def test_refinement_records():
    u = J("pe1_5d1", "own_unit.json"); assert u["passed"] == u["runs"] == 320
    p = J("pe1_5d1", "protocol", "protocol.json"); assert p["passed"] == p["runs"] == 120 and all(r["cpp_equals_sv"] for r in p["rows"])
    for f in ("seeded_bugs.json", "seeded_bugs_registered.json"):
        b = J("pe1_5d1", "protocol", f); assert b["detected"] == b["bugs"]
    rows = C("pe1_5d1", "perf.csv"); assert len(rows) == 44 and all(r["run"] == "run" and r["passed"] == "True" for r in rows)
    o = J("pe1_5d1", "off.json"); assert o["differences"] == [] and all(v["identical_records"] == v["listed"] for v in o["sets"].values())
    n = 0
    for g in ("reg", "own", "cfg", "guardb", "engb", "dmain", "pathcfg", "ownpath", "ownl1", "bugs"):
        d = J("pe1_5d1", "formal", ("partial_ownl1_ownl1" if g == "ownl1" else g) + ".json"); n += len(d["rows"]); assert all(r["as_planned"] for r in d["rows"]), g
    assert n == 95
    first = J("pe1_5d1", "formal", "reg_first_run_harness_error.json")      # the unfavourable first record is kept
    assert sum(1 for r in first["rows"] if not r["as_planned"]) == 2
    led = [json.loads(l) for l in open(R("results", "pe1_5d1", "formal", "ledger.jsonl")) if l.strip()]
    assert sum(e["seconds"] for e in led) < 12 * 3600 and all(e["budget"] == 3600 for e in led) and not any(e["result"] == "TIMEOUT" for e in led)
    assert not any(e["check"] in ("own_l1_1r1w", "own_l1_1rw_latency_2", "own_l1_l1_reset") for e in led)      # a check that timed out is not run again


def test_stage_e_lists_were_run_as_recorded():
    import pe1_5e as E
    man = J("pe1_5e", "run_manifest.json"); L = E.lists()
    total = 0
    for name, n in (("XE5", 48), ("XE1", 40), ("XE3", 18), ("XE3B", 9)):
        rows = C("pe1_5e", name.lower() + ".csv"); total += len(rows)
        assert [r["id"] for r in rows] == [x["id"] for x in man["lists"][name]] == [x["id"] for x in L[name]] and len(rows) == n
        assert all(r["run"] == "run" and r["passed"] == "True" for r in rows), name
        assert all(int(r["l0_reference_wrong"] or 0) == 0 and int(r["l1_reference_wrong"] or 0) == 0 and int(r["proto_violations"] or 0) == 0 for r in rows)
    assert total <= 150 and "ADDITIONAL" in man["notes"]["XE3B"]
    assert all(x["hw"]["L1OWNRC"] == 1 and "L1OWNPR" not in x["hw"] for v in L.values() for x in v)      # the provisional configuration


def test_wrong_hints_change_no_data_and_no_ownership_outcome():
    rows = C("pe1_5e", "xe1.csv")
    for r in rows:
        if r["config"] in ("inverted", "random"):
            ref = next(q for q in rows if q["config"] == "round_robin" and q["base"] == r["base"] and q["external"] == r["external"])
            for k in ("own_regions", "own_regions_released", "p0_read_words", "p0_write_words", "p1_read_words", "p1_write_words", "drain_bytes_wrong", "sa_denied"):
                assert r[k] == ref[k], (r["id"], k)


def test_agent_records():
    u = J("pe1_5e", "agent_unit.json"); assert u["passed"] == u["runs"] == 120
    for k in ("denied", "refused", "aborted", "flushes", "l1_resets", "software_retries", "control_aborted"):
        assert u["coverage"][k] > 0, k
    src = open(R("rtl", "sys", "sys_agent.v")).read()
    assert "STAND-IN" in src and "not a NoC" in src


def test_stage_e_formal_records():
    led = [json.loads(l) for l in open(R("results", "pe1_5e", "formal", "ledger.jsonl")) if l.strip()]
    assert sum(e["seconds"] for e in led) < 24 * 3600 and all(e["budget"] == 3600 for e in led)
    for g in ("agent", "ctl", "ebugs"):
        d = J("pe1_5e", "formal", g + ".json"); assert d["rows"], g
    a = {r["name"]: r for r in J("pe1_5e", "formal", "agent.json")["rows"]}
    assert all(a[n]["result_class"].startswith("INDUCTIVE") for n in ("agent_shared", "agent_fixed", "agent_reserve_3_credits", "agent_shared_4_credits_3_in_flight"))
    assert all(r["result_class"].startswith("INDUCTIVE") for r in J("pe1_5e", "formal", "ctl.json")["rows"])
    assert all(r["result_class"].startswith("EXPECTED COUNTEREXAMPLE") for r in J("pe1_5e", "formal", "ebugs.json")["rows"])


def test_the_model_extension_does_not_touch_the_frozen_model():
    src = open(R("model", "cycle", "sched_e.py")).read()
    assert "from model.cycle import sched as SC" in src and "dict(SC.K)" in src      # a copy of the constants, the frozen ones unchanged
    rows = C("pe1_5e", "model.csv")
    assert sum(1 for r in rows if r["role"].startswith("FIT")) == 1
    bad = {r["config"] for r in rows if r["error"] != "" and abs(float(r["error"])) > 0.1}
    assert bad == {"latency_256"}      # outside the validated domain, and reported so (docs/74 section 4)


def test_reports_are_up_to_date():
    for t in ("pe1_5d1_report.py", "pe1_5e_report.py", "pe1_5d_report.py"):
        r = subprocess.run([sys.executable, R("tools", t), "--check"], capture_output=True, text=True)
        assert r.returncode == 0, t + r.stdout
