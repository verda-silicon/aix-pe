"""Transaction and completion semantics on both protocol benches (docs/16, docs/18): the scenarios of tools/protocol.py, and the reference
checker's ability to see what it claims to see (tampered logs). Needs verilator and cmake."""
import os, shutil, tempfile

import pytest

from conftest import ROOT
import gen_params as GP, protocol as PR
from model.reference import memory_contract as MC

CFG = os.path.join(ROOT, "config", "proto.yaml")
HW = GP.load(CFG)["rtl"]


@pytest.fixture(scope="module")
def runs():
    out = tempfile.mkdtemp()
    return out, PR.run(CFG, out=out)


def test_every_scenario_passes_in_both_benches(runs):
    _, r = runs
    assert len(r) == 16 and all(x["passed"] and x["cpp_and_sv_logs_identical"] for x in r.values()), {k: x["violations"] for k, x in r.items() if not x["passed"]}
    for need in ("continuous_transfer", "single_beat_transfers", "multi_beat_partial_final_beat", "randomized_backpressure", "long_stall", "back_to_back_descriptors", "address_boundaries", "same_bank_conflicts",
                 "same_address_hazard", "concurrent_refill_and_vector_traffic", "reset_during_idle", "reset_during_active_transfer", "completion_ordering", "dependent_consumer_release"):
        assert need in r


def test_completion_counts_and_width(runs):
    _, r = runs
    assert r["back_to_back_descriptors"]["descriptors_completed"] == 6 and r["completion_ordering"]["descriptors_completed"] == 4
    assert r["multi_beat_partial_final_beat"]["link_words_accepted"] == 37 and r["multi_beat_partial_final_beat"]["dma_words_committed"] == 37
    assert r["width_limited_link"]["max_link_words_per_cycle"] == 2 and r["sender_exceeds_width"]["max_link_words_per_cycle"] == 2 and r["sender_exceeds_width"]["sender_over_width"]
    assert r["sender_exceeds_width"]["dma_words_committed"] == 40                                      # nothing lost although the sender misbehaves
    assert r["dependent_consumer_release"]["dependent_releases"] == 2
    x = r["reset_during_active_transfer"]
    assert x["resets"] == 1 and x["descriptors_accepted"] == 4 and x["descriptors_completed"] == 2 and x["dma_words_committed"] > 56      # the first epoch's descriptors are lost without completion; some of their words were committed
    assert r["same_address_hazard"]["hazards"] > 0 and all(v["hazards"] == 0 for k, v in r.items() if k != "same_address_hazard")
    assert all(not v["monitor_violations"] for v in r.values())


def tampered(runs, name, fn):
    out, _ = runs
    work = os.path.join(PR.P.BUILD, "protocol", "proto")
    lines = open(os.path.join(work, f"{name}.cpp.log")).read().splitlines()
    p = os.path.join(tempfile.mkdtemp(), "t.log"); open(p, "w").write("\n".join(fn(lines)) + "\n")
    return MC.check_log(os.path.join(out, f"{name}.stim"), p, HW)


def test_the_checker_sees_tampered_logs(runs):
    def drop_commit(L):
        i = next(k for k, l in enumerate(L) if l.startswith("wr ") and l.split()[2] == "1"); return L[:i] + L[i + 1:]
    def early_done(L):
        i = next(k for k, l in enumerate(L) if l.startswith("ddone")); d = L[i].split(); j = next(k for k, l in enumerate(L) if l.startswith("wr ") and int(l.split()[1]) >= int(d[1]) - 3)
        return L[:j] + [f"ddone {L[j].split()[1]}"] + L[j:i] + L[i + 1:]
    def dup_commit(L):
        i = next(k for k, l in enumerate(L) if l.startswith("wr ") and l.split()[2] == "1"); return L[:i + 1] + [L[i]] + L[i + 1:]
    def bad_data(L):
        i = next(k for k, l in enumerate(L) if l.startswith("wr ") and l.split()[2] == "1"); f = L[i].split(); f[4] = ("f" if f[4][0] != "f" else "0") + f[4][1:]; return L[:i] + [" ".join(f)] + L[i + 1:]
    def bad_read(L):
        i = next(k for k, l in enumerate(L) if l.startswith("rdata")); f = L[i].split(); f[3] = ("f" if f[3][0] != "f" else "0") + f[3][1:]; return L[:i] + [" ".join(f)] + L[i + 1:]
    def wide_beat(L):
        i = next(k for k, l in enumerate(L) if l.startswith("ltake")); f = L[i].split(); return L[:i] + [f"ltake {f[1]} 9"] + L[i + 1:]
    assert any("never committed" in v or "not committed" in v for v in tampered(runs, "continuous_transfer", drop_commit)["violations"])
    assert any("CP1" in v for v in tampered(runs, "completion_ordering", early_done)["violations"])
    assert any("CP2" in v for v in tampered(runs, "continuous_transfer", dup_commit)["violations"])
    assert any("data integrity" in v for v in tampered(runs, "continuous_transfer", bad_data)["violations"])
    assert any("MO2" in v for v in tampered(runs, "dependent_consumer_release", bad_read)["violations"])
    assert any("CT2" in v for v in tampered(runs, "continuous_transfer", wide_beat)["violations"])
    assert any("MO1" in v for v in MC.check_log(os.path.join(runs[0], "same_address_hazard.stim"), os.path.join(PR.P.BUILD, "protocol", "proto", "same_address_hazard.cpp.log"), HW)["violations"])      # reported unless declared expected
