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
        for f in j["sources"]:
            assert os.path.exists(os.path.join(ROOT, f)), (n, f)
    for n in J:
        if n.startswith("l1_rd_lb_"):
            assert "l1_rd_" + n[len("l1_rd_lb_"):] in J, n
        if n.startswith("l1_wr_ll_"):
            assert "l1_wr_" + n[len("l1_wr_ll_"):] in J, n
        if n.startswith("l1_top_org") and not n.startswith("l1_top_org0"):
            assert "l1_top_org0" + n[len("l1_top_org0"):] in J, n
