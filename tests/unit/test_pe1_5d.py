"""PE-1.5 stage d: the records of the stage are consistent with their lists and with the rules of docs/65 (no run of a simulator or solver here)."""
import csv, importlib.util, json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
sys.path[:0] = [R("tools"), ROOT]
J = lambda *p: json.load(open(R("results", "pe1_5d", *p))) if os.path.exists(R("results", "pe1_5d", *p)) else None


def test_the_defaults_are_the_subsystem_of_the_tag():
    import gen_params as GP
    g = GP.generics(GP.load(R("config", "pe14c_dev.yaml")))
    assert (g["L1CFGV"], g["L1OWN"], g["DOBYP"]) == (0, 0, 0)
    assert "L1OWN" not in GP.load(R("config", "pe14c_dev.yaml"))["rtl"]      # not filled into a historical configuration: its names and digests stay what they were
    top = open(R("rtl", "matrix_subsystem_top.sv")).read()
    assert re.search(r"parameter L1CFGV = 0,", top) and re.search(r"parameter L1OWN = 0,", top) and re.search(r"parameter DOBYP = 0,", top)
    assert "parameter OWN = 0" in open(R("rtl", "dma", "l0_dma_in.v")).read()


def test_the_engine_variant_is_the_original_except_at_the_marked_places():
    a, b = open(R("rtl", "dma", "l0_dma_out.v")).read().split("\n"), open(R("rtl", "dma", "l0_dma_out_b.v")).read().split("\n")
    import difflib
    d = list(difflib.ndiff(a, b))
    added = [l[2:] for l in d if l.startswith("+ ") and not l[2:].strip().startswith("//")]
    removed = [l[2:] for l in d if l.startswith("- ") and not l[2:].strip().startswith("//")]
    assert len(removed) <= 20 and len(added) <= 45, (len(removed), len(added))      # a copy with a small, bounded difference: the request stage and its formal block
    kept = [l for l in a if l in set(b)]
    assert len(kept) >= len(a) - 20                                                # the reads, the reservation, the response store, the egress and the completion are the original's lines
    assert any("assign sr_valid = done_iss; assign sr_id = aid;" in l for l in b)                   # the early source release is the original's


def test_regions_of_an_arena_plan():
    from model.planner import regions as RG
    w = dict(hardware=dict(L0WB=64))
    ops = [dict(kind="W", address=0, words=4, dma=0), dict(kind="W", address=4 * 64, words=4, dma=1), dict(kind="W", address=0, words=4, dma=2), dict(kind="R", address=16 * 64, words=2, egress=0)]
    plan = dict(policy=dict(alloc="arena", operand_arenas=1, cache_arenas=0), statistics=dict(operand_arena_words=8, cache_arena_words=0, result_arena_words=8), operations=ops, l1_words=64,
                dma={0: dict(after_sys=1), 1: dict(after_sys=1), 2: dict(after_sys=2)}, egress={0: dict(l1_phys=16 * 64)},
                arenas=[dict(kind="operand", arena=0, members=[0, 1], words=8), dict(kind="operand", arena=0, members=[2], words=4), dict(kind="result", arena=0, members=[0], words=2)])
    rg = RG.regions(w, plan)
    assert [(r["entry"], r["lo"], r["hi"], r["writer"], r["after_region"]) for r in rg] == [(0, 0, 8, 1, -1), (0, 0, 8, 1, 0), (1, 16, 24, 0, -1)]
    assert rg[0]["reads_dma"] == [0, 1] and rg[1]["reads_dma"] == [2] and rg[2]["reads_ops"] == [3] and rg[2]["egress"] == [0]


def test_the_performance_list_was_recorded_and_is_within_its_cap():
    man = J("run_manifest.json")
    if not man or not os.path.exists(R("results", "pe1_5d", "perf.csv")):
        return
    rows = list(csv.DictReader(open(R("results", "pe1_5d", "perf.csv"))))
    assert [x["id"] for x in man["list"]] == [r["id"] for r in rows] and len(rows) <= 100
    assert all(r["run"] in ("run", "not applicable") for r in rows) and all(r["passed"] == "True" for r in rows if r["run"] == "run")
    spec = importlib.util.spec_from_file_location("pe1_5d_tool", R("tools", "pe1_5d.py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    assert [x["id"] for x in m.perf_list()] == [x["id"] for x in man["list"]]      # the tool's list is the recorded one


def test_the_recorded_results_say_what_the_report_says():
    unit, off, prot, sb = J("own_unit.json"), J("off.json"), J("protocol", "protocol.json"), J("protocol", "seeded_bugs.json")
    if unit:
        assert unit["passed"] == unit["runs"] == 240
    if off:
        assert not off["differences"] and all(v["identical_records"] == v["listed"] for v in off["sets"].values())
    if prot:
        assert prot["passed"] == prot["runs"] and all(r["cpp_equals_sv"] is True and not r["failed"] for r in prot["rows"])
    if sb:
        assert all(r["detected_by_the_directed_scenario"] for r in sb["rows"])
    for f in sorted(os.listdir(R("results", "pe1_5d", "formal"))) if os.path.isdir(R("results", "pe1_5d", "formal")) else []:
        if not f.endswith(".json"):
            continue
        d = json.load(open(R("results", "pe1_5d", "formal", f)))
        for r in d["rows"]:
            # a result that is not a timeout was obtained inside the budget; a timeout is a timeout whenever the driver's kill took effect (two took 157 s to die under load)
            assert r["budget"] <= 3600 and (r["result_class"] == "TIMEOUT" or all(r.get(k, 0) <= 3605 for k in ("bmc_seconds", "induction_seconds", "cover_seconds"))), r["name"]
            if r["result_class"] == "INDUCTIVE":
                assert r["bmc"] == "PASS" and r["induction"] == "PASS"            # never inductive without both
            if r["result_class"].startswith(("TIMEOUT", "UNKNOWN", "NOT ESTABLISHED", "ERROR")):
                assert not r["as_planned"]                                         # never counted as a pass
            if r["group"] in ("ownpath", "pathcfg", "ownl1"):
                assert r["result_class"] != "INDUCTIVE"                            # no inductive composition is claimed
    if os.path.exists(R("docs", "67_pe1_5d_implementation_and_verification.md")):
        assert subprocess.run([sys.executable, R("tools", "pe1_5d_report.py"), "--check"], cwd=ROOT, capture_output=True).returncode == 0


def test_no_ci_result_is_claimed():
    for d in ("67_pe1_5d_implementation_and_verification.md", "68_pe1_5d_acceptance_risks_and_stage_e_plan.md"):
        if os.path.exists(R("docs", d)):
            t = open(R("docs", d)).read()
            assert "NO CI RESULT" in t and "CI passed" not in t and "CI: pass" not in t
