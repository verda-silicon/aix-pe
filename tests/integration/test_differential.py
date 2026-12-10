"""Differential tests between the three simulation layers and between the two RTL harnesses (docs/08_verification_strategy.md).

    C++ harness  vs  SV bench        every raw output file byte for byte, every counter              (RTL-SIMULATED both)
    RTL          vs  cycle model     cycles and every tile's completion cycle                        (CYCLE-SIMULATED)
    RTL          vs  reference       result rows (checked by the harness every row) and final memory (FUNCTIONAL-SIMULATED)
    RTL          vs  aix-arch        the cycles aix-arch recorded for the same run
Needs verilator and cmake. The 16x16 baseline workloads are included; the suites at full size are tests/regression.
"""
import os, shutil, tempfile

import pytest

from conftest import INDEX, ROOT, SMALL, WLDIR
import pe_run as P, workload as WL
from model.reference import pe_ref as REF
from model.cycle import pe_cycle as CY

IDS = [w["file"][:-8] for w in INDEX]


@pytest.mark.parametrize("ent", INDEX, ids=IDS)
def test_cpp_harness_equals_sv_bench(ent):
    r = P.diff(os.path.join(WLDIR, ent["file"]))
    assert r["equal"], r["differences"]
    assert r["cpp_passed"] and r["sv_passed"] and r["cycles_cpp"] == r["cycles_sv"] == ent["expected_cycles"]
    assert r["final_memory_mismatches_cpp"] == r["final_memory_mismatches_sv"] == 0
    assert set(r["files_compared"]) == {"ev", "cx", "cyc", "txn", "wtx", "dtx", "gtx"} and r["counters_compared"] > 300


@pytest.mark.parametrize("ent", INDEX, ids=IDS)
def test_three_layers_agree(ent):
    path = os.path.join(WLDIR, ent["file"])
    w = WL.load(path)
    out = tempfile.mkdtemp()
    r = P.run_cpp(path, out)
    assert r["ok"], r["errors"]
    # functional reference: the final memory contents, word for word
    ref = REF.final_memory(w)
    if ref is None:      # a looping list of vector operations: how often it repeats depends on timing, the reference does not define the memory
        assert w["vector"]["loop"]
    else:
        assert REF.read_l0final(os.path.join(out, "cpp.l0final"), w["hardware"]["L0WB"]) == ref
    # cycle model: total cycles and each tile's completion (not for workloads with injected stalls or drawn tile sizes, which the cycle model does not take)
    if not any(x in ent["config_id"] for x in ("stall", "irregular", "special")):
        m = CY.predict(w)
        done = {}
        for line in open(os.path.join(out, "cpp.ev")):
            f = line.split(",")
            if f[1] == "complete":
                done[int(f[2])] = int(f[0])
        assert m["cycles"] == r["cnt"]["cycles"] == ent["expected_cycles"]
        assert m["tile_completion_cycles"] == [done[t] for t in range(len(w["tiles"]))]
    shutil.rmtree(out, ignore_errors=True)


def test_runs_are_deterministic_and_the_seed_matters():
    path = os.path.join(WLDIR, "full_fresh_injected_stalls_w3.json.gz")
    a, b, c = (P.run_cpp(path, tempfile.mkdtemp(), extra=x) for x in ([], [], ["--seed", "7"]))
    assert a["cnt"] == b["cnt"] and a["ok"] and c["ok"]
    assert c["cnt"]["cls_p0_INJECTED_STALL"] != a["cnt"]["cls_p0_INJECTED_STALL"] or c["cnt"]["cycles"] != a["cnt"]["cycles"]
    r = P.diff(path, overrides=dict(seed=7))      # another seed: the two harnesses still agree
    assert r["equal"] and r["cpp_passed"], r["differences"]


def test_the_harness_refuses_a_workload_for_other_hardware_and_a_wrong_expectation():
    path = os.path.join(WLDIR, "full_fresh_unary_w1.json.gz")
    w = WL.load(path)
    d = tempfile.mkdtemp()
    # a wrong expected value: the run must fail (the checks are not vacuous)
    bad = dict(w, tiles=[dict(t, expected=("%08x" % (int(t["expected"][:8], 16) ^ 1)) + t["expected"][8:]) if t["id"] == 1 else t for t in w["tiles"]])
    WL.save(bad, os.path.join(d, "bad.json"))
    r = P.run_cpp(os.path.join(d, "bad.json"), d)
    assert not r["ok"] and any("tile 1 row 0 col 0" in e for e in r["errors"])
    # a workload made for other hardware than the executable
    other = dict(w, hardware=dict(w["hardware"], L0NB=8, L0DEPTH=w["hardware"]["L0DEPTH"] // 2))
    WL.save(other, os.path.join(d, "other.json"))
    import subprocess
    exe = P.build_cpp(P.config_for(w["hardware"]))
    s = subprocess.run([exe, "--workload", os.path.join(d, "other.json")], capture_output=True, text=True)
    assert s.returncode != 0 and "hardware mismatch" in s.stdout
    s = subprocess.run([exe, "--workload", os.path.join(d, "bad.json"), "--config", os.path.join(ROOT, "config", "pe.yaml")], capture_output=True, text=True)
    assert s.returncode != 0 and "not the configuration" in s.stdout


SEEDED = [  # (workload, RTL file, old, new, what)
    ("split_independent_binary_w2", "rtl/vector/l0_vsyn.v", "  assign crit = act && crit_r;", "  assign crit = 1'b0;", "criticality not signalled by the client"),
    ("full_resident_fill_w3", "rtl/memory/l0_warb.v", "      if (!req[i] || (fire && sel[i])) age[i] <= {AGW{1'b0}};", "      if (!req[i]) age[i] <= {AGW{1'b0}};", "age counter never reset"),
    ("irregular_tiles_gated_link_w3", "rtl/dma/l0_ingress.v", "  assign i_take = ({{(CW){1'b0}}, lim} < {{(IW){1'b0}}, free}) ? lim : free[IW-1:0];", "  assign i_take = lim;", "a full ingress buffer accepts"),
]


@pytest.mark.parametrize("case", SEEDED, ids=[c[4].replace(" ", "_") for c in SEEDED])
def test_seeded_rtl_bugs_fail_in_both_harnesses(case):
    """the same faulty RTL under both harnesses: both must report errors (three of the seeded bugs of aix-arch phase 5.2.4e.1)"""
    wl, fn, old, new, what = case
    text = open(os.path.join(ROOT, fn)).read()
    assert text.count(old) == 1
    ov = os.path.join(P.BUILD, "overlay", "bug_" + what.replace(" ", "_"))
    os.makedirs(ov, exist_ok=True)
    dst = os.path.join(ov, os.path.basename(fn))
    if not os.path.exists(dst) or open(dst).read() != text.replace(old, new):
        open(dst, "w").write(text.replace(old, new))
    r = P.diff(os.path.join(WLDIR, wl + ".json.gz"), overlay=ov, outdir=os.path.join(P.BUILD, "diff", "bug_" + wl))
    assert not r["cpp_passed"] and not r["sv_passed"], (what, r)
    assert r["errors_cpp"] > 0 and r["errors_sv"] > 0
