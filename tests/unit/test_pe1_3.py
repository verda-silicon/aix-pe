"""PE-1.3: the committed results say what the documents say (docs/24 to docs/28), nothing in them freezes a design, and the configuration checks refuse illegal points."""
import csv, json, os, sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
import gen_params as GP  # noqa: E402

R = os.path.join(ROOT, "results", "pe1_3")
C = lambda n: list(csv.DictReader(open(os.path.join(R, n))))
J = lambda *p: json.load(open(os.path.join(R, *p)))


def test_every_workload_run_passes_with_reference_images_and_without_violations():
    for f in ("reduced.csv", "target.csv"):
        rows = C(f)
        assert rows and all(r["passed"] == "True" and r["monitor_violations"] == "0" and r["l0_reference_wrong"] in ("0", "") and r["l1_reference_wrong"] in ("0", "") and r["hazards"] in ("0", "") for r in rows), f      # the hazard counter exists only with the vector client
        assert all(r["dropped_responses"] in ("0", "") and r["ignored_acknowledgments"] in ("0", "") and r["source_written_while_read"] in ("0", "") for r in rows)
        assert all(int(r["stored_plus_reserved_max"]) <= int(r["response_words"]) for r in rows if r["stored_plus_reserved_max"])


def test_target_scale_is_64x64_with_64_byte_words_on_four_and_eight_banks():
    rows = C("target.csv")
    assert {r["array"] for r in rows} == {"64x64"} and {r["word_bytes"] for r in rows} == {"64"} and {r["banks"] for r in rows} == {"4", "8"} and {r["policy"] for r in rows} >= {"0", "2", "3"}


def test_every_policy_and_both_issue_organisations_were_compared_on_identical_workloads():
    rows = C("reduced.csv")
    assert {r["policy"] for r in rows} == {"0", "1", "2", "3"} and {r["issue"] for r in rows} == {"0", "1"}
    by = {}
    for r in rows:
        by.setdefault((r["base"], r["experiment"], r["kw"]), set()).add(r["dma_in_words"])
    assert all(len(v) == 1 for v in by.values())      # the same words go into L0 whatever the hardware point
    out = {}
    for r in rows:
        out.setdefault((r["base"], r["experiment"], r["kw"]), set()).add(r["dma_out_words"])
    assert all(len(v) == 1 for v in out.values())     # and the same words leave it


def test_unit_and_protocol_and_interconnect():
    u = J("unit.json")
    assert u["runs"] == u["passed"] >= 600 and all(r["trace_identical"] and r["l1_rtl_is_reference"] for r in u["rows"])
    p = J("protocol", "protocol.json")
    assert p["runs"] == p["passed"] == 100 and all(r["cpp_equals_sv"] is True for r in p["rows"])
    assert all(r["identical"] == "True" for r in C("rx_equivalence.csv")) and len(C("rx_equivalence.csv")) == 12


def test_formal_results_are_reported_as_they_came_out():
    f = J("formal", "pe1_3.json")
    c = f["checks"]
    assert all(v["bmc"] == v["expected"] for v in c.values())
    assert c["rarb_nobound_R2_others"]["bmc"] == "FAIL" and c["rarb_nobound_R0_middle"]["bmc"] == "FAIL"      # the two findings are counterexamples
    for k in ("rarb_wait_R1", "rarb_wait_R3_b16", "dmao_invariants_ordered_4x4", "dmao_invariants_tagged", "miter_lemma_16_4", "miter_outputs_16_4"):
        assert c[k]["induction"] == "PASS", k
    assert len(f["seeded_bugs"]) == 10 and all(b["detected_by_formal"] for b in f["seeded_bugs"]) and all(b["detected_by_simulation"] is not False for b in f["seeded_bugs"])


def test_summary_counts_what_the_files_hold():
    s = J("summary.json")
    assert len(s["acceptance"]) == 17
    assert s["reduced"]["runs"] == len(C("reduced.csv")) and s["target"]["runs"] == len(C("target.csv")) and s["screening"]["points"] == len(C("screening.csv"))
    assert s["candidate"] == "R3 bound 16, ordered 16"
    assert [a["n"] for a in s["acceptance"] if not a["met"]] in ([], [17])      # criterion 17 is recorded after the CI run of the results commit


def test_the_working_candidate_is_a_separate_configuration_and_no_historical_default_changed():
    c = GP.load(os.path.join(ROOT, "config", "pe13_candidate.yaml"))["rtl"]
    assert (c["R"], c["C"], c["L0NB"], c["L0WB"], c["L0NB"] * c["L0WB"] * c["L0DEPTH"], c["INGORG"], c["INGQ"] * c["L0WB"], c["INGNI"], c["L0WARB"]) == (64, 64, 8, 64, 256 * 1024, 2, 1024, 4, 4)
    for f in ("baseline.yaml", "baseline_target.yaml", "dev.yaml", "pe.yaml", "proto.yaml", "proto_b8.yaml"):
        r = GP.load(os.path.join(ROOT, "config", f))["rtl"]
        assert (r["L0RX"], r["DMAO"], r["INGORG"], r["DMADQ"]) == (0, 0, 0, 2), f


@pytest.mark.parametrize("bad", [dict(DMAO=1, L0RX=0), dict(L0RLAT=4, L0RX=0), dict(DOISS=0, DORW=10, DONL=4), dict(DOEGQ=6, DONO=4), dict(DONO=8, DONL=4), dict(L0RPOL=3, L0RX=0), dict(INGORG=2, INGQ=10)])
def test_illegal_lane_counts_widths_and_capacities_are_refused(bad):
    c = GP.load(os.path.join(ROOT, "config", "pe13_dev.yaml"))
    c["rtl"].update(bad)
    with pytest.raises(AssertionError):
        GP.validate(c, "bad")


def test_the_lane_modules_do_not_elaborate_with_illegal_parameters():
    import subprocess
    for top, src, g in (("l0_ingress_lanes", ["rtl/dma/l0_ingress_lanes.v"], dict(QW=10, NL=4, NI=4, NO=4)), ("l0_ingress_lanes", ["rtl/dma/l0_ingress_lanes.v"], dict(QW=12, NL=3, NI=3, NO=3)),
                        ("l0_dma_out", ["rtl/dma/l0_dma_out.v", "rtl/dma/l0_ingress_lanes.v"], dict(NLO=3, NO=3, ORW=12)), ("l0_dma_out", ["rtl/dma/l0_dma_out.v", "rtl/dma/l0_ingress_lanes.v"], dict(ISS=1, ORW=32, TGW=4))):
        r = subprocess.run(["verilator", "--lint-only", "-Wno-fatal", "--top-module", top] + [f"-G{k}={v}" for k, v in g.items()] + src, cwd=ROOT, capture_output=True, text=True)
        assert r.returncode != 0 and "PE_ILLEGAL_PARAMETERS" in r.stderr, (top, g)
    r = subprocess.run(["verilator", "--lint-only", "-Wno-fatal", "-Wno-WIDTH", "-Wno-UNUSED", "--top-module", "l0_ingress_lanes", "-GQW=16", "-GNL=4", "rtl/dma/l0_ingress_lanes.v"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-300:]
