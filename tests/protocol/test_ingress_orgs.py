"""PE-1.2: the ingress organisations (docs/22). Models: stream order, the acceptance rules, the equivalences and the costs that the
comparison rests on. RTL: every organisation against its cycle-exact model (tools/ingress_unit.py), on a subset here; `make pe1_2` runs all."""
import os, subprocess, sys
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
from model.reference import ingress_models as IM  # noqa: E402
import ingress_unit as IU  # noqa: E402
import ingress_dse as D  # noqa: E402

STIM = IU.stimuli(4, 4)


@pytest.mark.parametrize("org", range(5))
@pytest.mark.parametrize("name", sorted(STIM))
def test_model_keeps_order_and_delivers_everything(org, name):
    off, srv, pw = STIM[name]
    r = IM.run(org, 16, 4, 4, off, srv, pw, words=500)      # run() asserts the order of every word taken
    assert r["complete"] and r["words"] == 500
    for count, take, o_count, o_take, level in r["trace"]:
        assert take <= count and take <= pw and o_take <= o_count <= min(level, 4) and level <= 16      # CT1, CT2; never presents what it does not hold


@pytest.mark.parametrize("name", sorted(STIM))
def test_lane_organisations_behave_exactly_as_the_generalized_fifo(name):
    off, srv, pw = STIM[name]
    a = IM.run(0, 16, 4, 4, off, srv, pw, words=500)["trace"]
    assert IM.run(2, 16, 4, 4, off, srv, pw, words=500)["trace"] == a and IM.run(3, 16, 4, 4, off, srv, pw, words=500)["trace"] == a


def test_framed_organisations_pay_with_padding_and_head_of_line_blocking():
    off, srv = [4], [4, 4, 1, 0, 4, 2]
    a, b, e = (IM.run(o, 16, 4, 4, off, srv, 2, words=800) for o in (0, 1, 4))
    assert a["hol_cycles"] == 0 and a["padding_mean"] == 0
    assert b["padding_mean"] > 0 and b["hol_cycles"] > 0 and b["cycles"] > a["cycles"]      # two-word beats leave half of every four-slot frame empty
    assert e["padding_mean"] == 0 and e["cycles"] >= a["cycles"]                          # two-word beats fill the two-slot frames of E
    one = IM.run(1, 16, 4, 4, [1], [0], 4, words=64, max_cycles=40)                        # one-word beats, nothing taken: B holds 4 words in 16 slots
    assert one["level_max"] == D.guaranteed("B", 16) == 4 and D.guaranteed("E", 16) == 8 and D.guaranteed("A", 16) == D.guaranteed("C", 16) == D.guaranteed("D", 16) == 16


def test_capacity_classes_cover_nominal_native_and_guaranteed():
    for org in D.ORG:
        c = dict((cls, q) for q, cls in D.capacities(org))
        assert any("nominal_16" in k for k in c) and any("native_minimal" in k for k in c)
    assert dict(D.capacities("B"))[64] == "guaranteed_16" and "guaranteed_16" in dict(D.capacities("E"))[32]
    assert D.full_beat_capacity("B", 16, 4) == 16 and D.full_beat_capacity("B", 16, 1) == 4 and D.full_beat_capacity("E", 16, 4) == 16 and D.full_beat_capacity("E", 16, 2) == 16


@pytest.mark.skipif(subprocess.run(["which", "verilator"], capture_output=True).returncode != 0, reason="needs Verilator")
@pytest.mark.parametrize("org", range(5))
def test_rtl_equals_model_cycle_by_cycle(org):
    exe = IU.build(org, 16, 4, 4, 8)
    for name in ("reader_stalls", "random_both", "width_2_random", "width_1_reader_stalls", "long_stall"):
        off, srv, pw = STIM[name]
        m = IM.run(org, 16, 4, 4, off, srv, pw, words=600)
        r = subprocess.run([exe, "600", str(pw), ",".join(map(str, off)), ",".join(map(str, srv))], capture_output=True, text=True)
        lines = r.stdout.strip().splitlines()
        assert r.returncode == 0 and lines[-1].split()[3] == "0", (name, lines[-1])
        assert [tuple(int(x) for x in l.split()[:5]) for l in lines[:-1]] == m["trace"], name
