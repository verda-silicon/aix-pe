"""Self-tests of the verification infrastructure (tools/vinfra.py) on a TOY module: no design of the project is elaborated, simulated or proved here."""
import json, os, shutil, sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import vinfra as V  # noqa: E402

pytestmark = pytest.mark.skipif(not (shutil.which("yosys") and shutil.which("yosys-smtbmc") and shutil.which("z3")), reason="yosys / yosys-smtbmc / z3 not installed")
TOY = "tests/vinfra/toy.sv"


def spec(name, **k):
    s = dict(name=name, top="toy", sources=[TOY], defines=["TOY_FORMAL"], mode="bmc", depth=14, timeout=60, expect=dict(asserts=1, assumes=1, covers=1), provenance={"a_reset": "harness: reset in the first cycle"})
    s.update(k); return s


@pytest.fixture
def led(tmp_path):
    return V.Ledger("pe2_infra_selftest", dict(formal=600), path=str(tmp_path / "ledger.jsonl"))


def test_a_sound_check_is_established_with_matching_counts_and_reached_cover(led):
    assert V.formal_check(led, spec("ok"))["outcome"] == "ESTABLISHED"
    assert V.formal_check(led, spec("ok_cover", mode="cover"))["outcome"] == "ESTABLISHED"
    L = led.lines(); assert [e["event"] for e in L] == ["planned", "result"] * 2 and not led.incomplete()


def test_property_count_mismatch_and_inactive_formal_block_are_refused_before_any_solver_run(led):
    r = V.formal_check(led, spec("count", expect=dict(asserts=2, assumes=1, covers=1)))
    assert r["outcome"] == "AUDIT FAILED" and any("PROPERTY COUNT" in f for f in r["findings"])
    r = V.formal_check(led, spec("inactive", defines=[]))
    assert r["outcome"] == "AUDIT FAILED" and any("FORMAL BLOCK INACTIVE" in f for f in r["findings"])


def test_an_assumption_without_declared_provenance_is_refused(led):
    r = V.formal_check(led, spec("prov", defines=["TOY_FORMAL", "TOY_EXTRA_ASSUME"], expect=dict(asserts=1, assumes=2, covers=1)))
    assert r["outcome"] == "AUDIT FAILED" and any("ASSUMPTION WITHOUT PROVENANCE" in f and "a_extra" in f for f in r["findings"])
    r = V.formal_check(led, spec("prov2", provenance={"a_reset": "x", "a_ghost": "declared but absent"}))
    assert any("DECLARED ASSUMPTION NOT ELABORATED" in f for f in r["findings"])


def test_vacuity_is_detected_by_cover_and_liveness_of_assertions_by_the_canary(led):
    vac = dict(defines=["TOY_FORMAL", "TOY_VACUOUS"], expect=dict(asserts=1, assumes=2, covers=1), provenance={"a_reset": "x", "a_never": "deliberately vacuous"})
    assert V.formal_check(led, spec("vac_bmc", **vac))["outcome"] == "ESTABLISHED"                 # the assertion "holds" vacuously ...
    assert V.formal_check(led, spec("vac_cover", mode="cover", **vac))["outcome"] == "VACUITY: COVER NOT REACHED"      # ... and the cover run says so
    can = dict(defines=["TOY_FORMAL", "TOY_CANARY"], expect=dict(asserts=2, assumes=1, covers=1), want="FAIL")
    assert V.formal_check(led, spec("canary", **can))["outcome"] == "CANARY FOUND (non-vacuous)"
    assert V.formal_check(led, spec("canary_vac", defines=["TOY_FORMAL", "TOY_CANARY", "TOY_VACUOUS"], expect=dict(asserts=2, assumes=2, covers=1), want="FAIL",
                                    provenance={"a_reset": "x", "a_never": "y"}))["outcome"] == "VACUITY: CANARY NOT FOUND"


def test_ledger_budget_stop_incomplete_runs_and_no_rerun_after_timeout(tmp_path):
    led = V.Ledger("pe2_infra_selftest", dict(sim=2, formal=100), path=str(tmp_path / "l.jsonl"))
    a = led.plan("sim", "k1", 1, dict(name="a")); led.result(a, "k1", "PASS", 1, {})
    led.plan("sim", "k2", 1, dict(name="b"))                                     # never finished: INCOMPLETE, still counted
    assert [e["name"] for e in led.incomplete()] == ["b"] and led.used("sim") == 2
    with pytest.raises(V.InfraError, match="STOP before exceeding"):
        led.plan("sim", "k3", 1, dict(name="c"))
    t = led.plan("formal", "kt", 60, dict(name="t")); led.result(t, "kt", "TIMEOUT", 60, {})
    with pytest.raises(V.InfraError, match="never run again"):
        led.plan("formal", "kt", 10, dict(name="t again"))
    assert led.used("formal") == 60 and len(led.lines()) == 5                    # nothing was removed


def test_manifest_identifies_sources_configuration_and_snapshot(tmp_path):
    p = tmp_path / "x.v"; p.write_text("module x; endmodule\n")
    m1 = V.manifest("pe2_infra_selftest", "m", [str(p)], dict(W=48), "cmd", out=str(tmp_path))
    p.write_text("module x; wire a; endmodule\n")
    m2 = V.manifest("pe2_infra_selftest", "m", [str(p)], dict(W=48), "cmd", out=str(tmp_path))
    m3 = V.manifest("pe2_infra_selftest", "m", [str(p)], dict(W=56), "cmd", out=str(tmp_path))
    assert len({m1["key"], m2["key"], m3["key"]}) == 3 and m1["snapshot"]["revision"].startswith("be36f63") and m1["snapshot"]["clean"]
    assert set(m1["tools"]) == {"verilator", "yosys", "z3", "python"} and json.load(open(tmp_path / "m.json"))["key"] == m3["key"]
