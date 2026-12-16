"""PE-1.5a (the formal carry-over, docs/55): what can be checked without a solver.

The proofs themselves are run by formal/pe1_5a.py (minutes to an hour); these tests guard the RECORD: the check list obeys the approved budget, every probe of a
harness is connected, the assumption-guarantee matrix lists every assumption, the RTL is that of the closure, and the report is the one the results give.
"""
import importlib.util, json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def _checks():
    d = _load("pe1_5a_driver", R("formal", "pe1_5a.py")); d.load_checks()
    return d


def test_every_check_is_inside_the_approved_budget_and_named_once():
    d = _checks()
    names = [c["name"] for c in d.CHECKS]
    assert len(names) == len(set(names)) and len(names) > 100
    assert d.PER_CHECK == 3600 and all(c["budget"] <= 3600 for c in d.CHECKS)                    # docs/54: 3,600 s per solver check
    rows = {c["row"] for c in d.CHECKS}
    assert {"FA5", "FA6", "FA7", "FA8", "FA9", "FA10", "FA11", "FA12", "FA13"} <= rows


def test_every_probe_cell_of_a_harness_is_connected_by_its_checks():
    d = _checks()
    for c in d.CHECKS:
        if not c.get("probes"):
            continue
        harness = next(f for f in c["files"] if os.sep + "formal" + os.sep in f)
        cells = set(re.findall(r"\bpb_(p_\w+)\s*\(", open(harness).read()))
        wired = {re.match(r"\w+", p).group(0) for p, _ in c["probes"]}
        assert cells == wired, (c["name"], sorted(cells ^ wired))


def test_no_check_switches_on_a_modules_own_assumptions_unlisted():
    d = _checks()
    for c in d.CHECKS:
        assert set(c.get("rtl_defines", [])) <= {"FORMAL", "FORMAL_L1", "FORMAL_RARB"}, c["name"]
        if c["group"] in ("rt", "rt2", "rtcov", "path", "both", "pipe", "amap"):
            assert not c.get("rtl_defines"), c["name"]                                           # the composed checks assume nothing of any module


def test_the_matrix_lists_every_assumption_of_the_files_it_names():
    ag = _load("pe1_5a_ag", R("tools", "pe1_5a_ag.py"))
    import yaml
    M = yaml.safe_load(open(R("formal", "pe1_5a", "ag_matrix.yaml")))
    listed = {}
    for e in M["assumptions"]:
        for f in [e["file"]] + e.get("also_in", []):
            for t in e.get("text", []) + e.get("alt_text", []):
                listed.setdefault(f, []).append(ag.norm(t))
        if e["kind"] == "module":
            assert e.get("discharged_by") and all(k in e["compatibility"] for k in ("parameters", "temporal", "reset", "identity")) and e.get("proof_order"), e["id"]
    n = 0
    for f in M["files"]:
        for line, stmt, whole in ag.assumes_in(R(f)):
            n += 1
            assert any(stmt in t or t in whole for t in listed.get(f, [])), (f, line, stmt)
    assert n >= 30


def test_the_rtl_is_that_of_the_closure_tag():
    """Stage a was verification only: its results are results on the RTL of the tag. Stage d (docs/65) changes RTL, and this test says exactly where: every
    file of the tag is byte-identical except the three below, whose stage-d parameters default to the behaviour of the tag (results/pe1_5d/off.json), and the
    stage-d modules are new files."""
    changed = subprocess.run(["git", "diff", "--name-only", "pe1_4-closure", "--", "rtl"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    new = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "--", "rtl"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    at_tag = set(subprocess.run(["git", "ls-tree", "-r", "--name-only", "pe1_4-closure", "--", "rtl"], cwd=ROOT, capture_output=True, text=True).stdout.split())
    stage_d = {"rtl/l1/l1_cfg.v", "rtl/l1/l1_own.v", "rtl/l1/l1_front.v", "rtl/dma/l0_dma_out_b.v", "rtl/dma/l0_dma_out_guard_b.v", "rtl/sys/sys_agent.v"}      # (the last: stage e)
    # stage f.2 (docs/80, AC-74: read latency 4) is the first to change files of the L1 itself: two more read stages in the bank, the guard's and the interconnect's
    # parameter checks, and the formal memory assumption of the two read channels; latency 1 and 2 are unchanged (results/pe1_5f2: the unit grid's historical points
    # identical, the mechanisms-off records identical)
    # and, for the formal closure of the same stage, formal statements only (inside `ifdef FORMAL_L1): the flush-aware invariant and lemma S2 in the read channel,
    # lemma S1 (three lines) in the write channel
    rlat4 = {"rtl/l1/l1_bank.v", "rtl/l1/l1_guard.v", "rtl/l1/l1_xbar.v", "rtl/l1/l1_rd.v", "rtl/l1/l1_rd_lb.v", "rtl/l1/l1_wr.v"}
    assert {f for f in changed if f in at_tag} == {"rtl/dma/l0_dma_in.v", "rtl/matrix_subsystem_top.sv", "rtl/files.f"} | rlat4
    assert {f for f in set(changed) | set(new) if f not in at_tag} == stage_d
    assert not stage_d & at_tag


def test_the_record_is_consistent():
    p = R("results", "pe1_5a", "pe1_5a.json")
    if not os.path.exists(p):
        return
    D = json.load(open(p))
    d = _checks()
    assert {r["name"] for r in D["rows"]} == {c["name"] for c in d.CHECKS}                        # the recorded run is the whole list
    for r in D["rows"]:
        assert r["result_class"] and r["budget"] <= 3600
        for k in ("bmc_seconds", "induction_seconds", "cover_seconds"):
            assert r.get(k, 0) <= 3605, (r["name"], k)
        if r["result_class"] == "INDUCTIVE":
            assert r["bmc"] == "PASS" and r["induction"] == "PASS"                                # never inductive without both
        if r["result_class"] in ("TIMEOUT", "UNKNOWN"):
            assert not r["as_planned"]                                                            # never counted as a pass
    assert subprocess.run([sys.executable, R("tools", "pe1_5a_ag.py")], cwd=ROOT, capture_output=True).returncode == 0
    assert subprocess.run([sys.executable, R("tools", "pe1_5a_report.py"), "--check"], cwd=ROOT, capture_output=True).returncode == 0
