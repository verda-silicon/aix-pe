"""PE-1.4 closure (docs/38, docs/39): checks that need no simulator."""
import importlib.util, os, subprocess, sys, time

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _load(path, name):
    s = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path)); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


def test_a_timed_out_solver_job_ends_only_its_own_processes():
    """docs/38 section 10: before the closure a timeout ran `pkill z3` and ended the solvers of every other job on the machine."""
    S = _load("formal/solver.py", "formal_solver")
    other = subprocess.Popen(["sleep", "30"])                                   # stands for the solver of another job
    marker = f"closure_marker_{os.getpid()}"
    try:
        t0 = time.time()
        with pytest.raises(subprocess.TimeoutExpired):
            S.run(["sh", "-c", f"sleep 31 & sleep 32 & wait # {marker}"], timeout=1)      # a job with children, as yosys-smtbmc has z3
        assert time.time() - t0 < 10
        time.sleep(0.3)
        assert other.poll() is None, "the timeout ended a process that was not the job's"
        left = subprocess.run(["pgrep", "-f", marker], capture_output=True, text=True).stdout.split()
        assert not left, "the job's own processes survived the timeout"
    finally:
        other.kill()


def test_no_formal_driver_of_this_repository_kills_by_name():
    for f in ("formal/pe1_3.py", "formal/contracts.py", "formal/pe1_4.py"):
        assert "pkill" not in open(os.path.join(ROOT, f)).read(), f


def test_a_finished_job_returns_its_output():
    S = _load("formal/solver.py", "formal_solver")
    r = S.run([sys.executable, "-c", "print('Status: PASSED')"], timeout=20)
    assert r.returncode == 0 and "Status: PASSED" in r.stdout


def test_closure_configurations_are_separately_named_and_default_off():
    """docs/38: the closed path is selected by parameters whose defaults leave every earlier configuration as it was."""
    sys.path[:0] = [os.path.join(ROOT, "tools")]
    import gen_params as GP
    for n in ("pe14c_dev", "pe14c_candidate"):
        c = GP.load(os.path.join(ROOT, "config", n + ".yaml"))
        assert c["name"] == n and c["rtl"]["DMAC"] == 1 and c["rtl"]["L1CV"] == 2 and "NOT a frozen design" in open(os.path.join(ROOT, "config", n + ".yaml")).read()
    for n in ("pe14_dev", "pe14_candidate", "pe13_candidate", "pe13_dev", "baseline", "pe"):
        c = GP.load(os.path.join(ROOT, "config", n + ".yaml"))
        assert c["rtl"]["DMAC"] == 0 and c["rtl"]["L1CV"] == 1, n
    top = open(os.path.join(ROOT, "rtl", "matrix_subsystem_top.sv")).read()
    assert "parameter L1CV = 1," in top and "parameter DMAC = 0," in top
    assert "parameter CV = 1," in open(os.path.join(ROOT, "rtl", "l1", "l1_top.v")).read()


def test_refusal_codes_agree_between_the_reference_and_the_contract_document():
    V = _load("model/reference/v3_contract.py", "v3_contract")
    hw = dict(L0WB=8, L0NB=4, L0DEPTH=64, L0MASKG=1, L1MASKG=1, L1NB=8, L1DEPTH=2048, C=8)
    d = dict(base=0, words=4, last=0, glg=2, g0=0, l1=64, id=1)
    win = (0, 16384)
    assert V.code(d, hw, win, set(), 0) == 0
    assert V.code(dict(d, words=0), hw, win, set(), 0) == 1 and V.code(dict(d, l1=65), hw, win, set(), 0) == 2 and V.code(dict(d, last=9), hw, win, set(), 0) == 3
    assert V.code(dict(d, l1=16384 * 8 - 16), hw, win, set(), 0) == 4 and V.code(dict(d, l1=0xFFFFFFF8, words=65535), hw, win, set(), 0) == 4      # the end of the run does not fit in 32 bits: no wrap
    assert V.code(d, hw, win, {1}, 0) == 5 and V.code(dict(d, glg=3), hw, win, set(), 0) == 7 and V.code(dict(d, base=254), hw, win, set(), 0) == 7
    assert V.code(dict(d, words=0, l1=65), hw, win, {1}, 0) == 1      # the lowest code that applies
    doc = open(os.path.join(ROOT, "docs", "39_l1_dma_contract_v3.md")).read()
    assert "1 ZERO, 2 ALIGN, 3 LAST, 4 RANGE, 5 DUPID, 6 EPOCH, 7 REGION" in doc


# ---------------------------------------------------------------- package O1: the alternative organisations of the L1 channels (docs/43)
def test_the_alternative_organisations_are_off_by_default_everywhere():
    sys.path[:0] = [os.path.join(ROOT, "tools")]
    import glob
    import gen_params as GP
    for p in sorted(glob.glob(os.path.join(ROOT, "config", "*.yaml"))):
        if not p.endswith("schema.yaml"):
            assert GP.load(p)["rtl"]["L1ORG"] == 0, p
    top = open(os.path.join(ROOT, "rtl", "l1", "l1_top.v")).read()
    assert "parameter ORG = 0" in top and "PE_ILLEGAL_PARAMETERS_l1_top_ORG_bit_1_needs_CV_2" in top


def test_every_seeded_bug_of_the_alternatives_names_text_that_occurs_once():
    org = _load(os.path.join(ROOT, "tools", "pe1_4c_org.py"), "pe1_4c_org")
    assert len(org.MUTATIONS) >= 10 and len({m["name"] for m in org.MUTATIONS}) == len(org.MUTATIONS)
    for m in org.MUTATIONS:
        s = open(os.path.join(ROOT, m["file"])).read()
        for old, new in m["pairs"]:
            assert s.count(old) == 1 and old != new, m["name"]


def test_where_the_alternative_organisations_exist():
    org = _load(os.path.join(ROOT, "tools", "pe1_4c_org.py"), "pe1_4c_org2")
    assert org.exists({}, 3)
    assert not org.exists(dict(NLR=2, NLW=2), 1) and not org.exists(dict(NLR=2, NLW=2), 2)      # a link of four words on two lanes
    assert org.exists(dict(NLR=8, NLW=8, NI=8, NO=8), 3) and not org.exists(dict(NLR=3), 1)
    assert org.exists(dict(NLR=2, NLW=2), 0)


def test_the_synthesis_jobs_of_the_closure_name_existing_files_and_pair_every_alternative_with_a_reference():
    sys.path[:0] = [os.path.join(ROOT, "synth")]
    syn = _load(os.path.join(ROOT, "synth", "pe1_4c.py"), "synth_pe1_4c")
    J = syn.jobs()
    for n, j in J.items():
        for f in j.get("sources", []):      # the integrated subsystem is read from rtl/files.f
            assert os.path.exists(os.path.join(ROOT, f)), (n, f)
    for n in J:
        if n.startswith("l1_rd_lb_"):
            assert "l1_rd_" + n[len("l1_rd_lb_"):] in J, n
        if n.startswith("l1_wr_ll_"):
            assert "l1_wr_" + n[len("l1_wr_ll_"):] in J, n
        if n.startswith("l1_top_org") and not n.startswith("l1_top_org0"):
            assert "l1_top_org0" + n[len("l1_top_org0"):] in J, n


# ---------------------------------------------------------------- Group E (docs/44) and the models (docs/45)
def _dse():
    sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
    return _load(os.path.join(ROOT, "tools", "pe1_4c_dse.py"), "pe1_4c_dse_t")


def test_the_manifest_of_group_e_is_the_lists_of_the_tool():
    import json
    E = _dse()
    man = json.load(open(os.path.join(ROOT, "results", "pe1_4_closure", "e_manifest.json")))
    for st in E.STAGES:
        assert [x["id"] for x in man["stages"][st]] == [x["id"] for x in E.experiments(st)], st
    held = [n for n, s in E.CSPECS.items() if s["held_out"]]
    assert man["held_out_set"] == held and len(held) >= 20 and all(E.CSPECS[n]["R"] == 64 for n in held)      # section 16 of the plan: at least twenty at the target scale


def test_the_rings_of_the_capacity_plan_never_hold_two_live_blocks_in_one_place():
    E = _dse()
    w = dict(hardware=dict(L0WB=64), sim=dict(options={}), dma=dict(transfers=[dict(id=i, kind="AB"[i & 1], block=i // 2, initial=0, words=[16, 256][i & 1], data_offset=136 * i) for i in range(40)]),
             egress=[dict(id=i, words=64, l1_address=100000 + 4096 * i) for i in range(20)])
    w = E.capacity_plan(w, 1024, ("test", 4, 0, 0))
    cp, ops = w["capacity_plan"], w["l1_system"]
    assert cp["operand_ring_words"] + cp["result_ring_words"] == 1024
    refills = [o for o in ops if o["kind"] == "W"]; drains = [o for o in ops if o["kind"] == "R"]
    assert len(refills) == 40 and len(drains) == 20
    for i, o in enumerate(refills):      # a refill lies in the operand ring and waits for every older transfer whose words it overwrites
        a, b = o["address"] // 64, o["address"] // 64 + o["words"]
        assert 0 <= a and b <= cp["operand_ring_words"]
        over = [q["dma"] for q in refills[:i] if q["address"] // 64 < b and a < q["address"] // 64 + q["words"]]
        # refills are presented in their order and transfers complete in theirs (the harness's `dcur`): when this refill is presented, every transfer that any
        # refill up to it waits for is done, and with it every older one. So each block it overwrites must be no younger than the youngest such transfer
        need = max([d for q in refills[:i + 1] for d in q["after_dma"]] or [-1])
        assert set(o["after_dma"]) <= set(over) and all(d <= need for d in over)
    for e in w["egress"]:
        assert cp["operand_ring_words"] * 64 <= e["l1_phys"] < 1024 * 64 and all(ops[x]["kind"] == "R" for x in e["after_sys"])
    assert all(t["after_sys"] == i for i, t in enumerate(w["dma"]["transfers"]))


def test_the_cycle_model_of_the_l1_is_deterministic_and_keeps_its_limits():
    sys.path[:0] = [ROOT]
    from model.cycle import l1cyc as M
    hw = dict(NB=8, TP=1, RLAT=1, NP=1, NI=4, NO=4, NLR=4, NLW=4, RQ=4, WQ=4, RB=16, WF=16, POL=1)
    ops = [dict(idx=0, port=0, kind="R", addr=0, words=64), dict(idx=1, port=0, kind="W", addr=512, words=64, deps=[0]), dict(idx=2, port=0, kind="R", addr=512, words=8, deps=[1])]
    a, b = M.L1(hw, cv=1).run([dict(o) for o in ops]), M.L1(hw, cv=1).run([dict(o) for o in ops])
    assert a["finished"] and a["cycles"] == b["cycles"] and a["stats"]["read_words"][0] == 72 and a["stats"]["write_words"][0] == 64
    assert a["stats"]["store_max"][0] <= 16 and a["stats"]["fifo_max"][0] <= 16 and a["stats"]["rout_max"][0] <= 4
    assert a["ops"][1]["acc"] > a["ops"][0]["done"] and a["ops"][2]["acc"] > a["ops"][1]["done"]
    slow = M.L1(dict(hw, NB=1), cv=1).run([dict(o) for o in ops])      # one bank: one read per cycle
    assert slow["cycles"] > a["cycles"] * 3
    arb = M.Arb(4, 4, 0)
    assert arb.pick([1, 1, 1, 1], [3, 3, 0, 3]) == 2 and arb.pick([1, 1, 0, 1], [3, 3, 0, 3]) == 0      # R4: the urgent channel first; without one, round robin from the pointer
