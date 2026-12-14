"""PE-1.4: the committed results say what the documents say (docs/29 to docs/34), nothing in them freezes a design, the default subsystem has no L1 RTL, and the configuration checks refuse illegal L1 points."""
import csv, json, os, sys

import pytest
import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
import gen_params as GP  # noqa: E402

R = os.path.join(ROOT, "results", "pe1_4")
C = lambda n: list(csv.DictReader(open(os.path.join(R, n))))
J = lambda *p: json.load(open(os.path.join(R, *p)))


def test_every_derived_workload_run_passes_with_reference_images_and_without_violations():
    for f in ("reduced.csv", "target.csv", "target_added.csv", "heldout.csv"):
        rows = [r for r in C(f) if r["passed"] == "True"]
        assert rows and all(r["proto_violations"] == "0" and r["l0_reference_wrong"] in ("0", "") and r["l1_reference_wrong"] in ("0", "") and r["l1_reference_missing"] in ("0", "") for r in rows)
        assert all(r["system_port_errors"] in ("0", "") for r in rows)
    assert all(r["passed"] == "True" for f in ("reduced.csv", "target_added.csv", "heldout.csv") for r in C(f))


def test_the_one_planned_target_run_that_failed_is_a_capacity_refusal_and_is_reported():
    bad = [r for r in C("target.csv") if r["passed"] != "True"]
    assert len(bad) == 1 and "lower half of this L1" in bad[0]["errors"] and bad[0]["base"] == "t64_split_post_b8"
    assert "t64_split_post_b8" in open(os.path.join(ROOT, "docs", "34_pe1_4_acceptance.md")).read()
    assert any(r["base"] == "t64_split_post_b8" and r["l1_rtl"] == "1" and r["passed"] == "True" for r in C("target_added.csv"))


def test_small_m_set_at_the_validation_target():
    rows = [r for r in C("target.csv") if r["experiment"] == "small_m" and r["hardware"] == "8 banks 1R1W (centre)"]
    assert {r["array"] for r in rows} == {"64x64"}
    assert {(int(r["m"]), r["residency"]) for r in rows} >= {(m, k) for m in (1, 2, 4, 8, 16, 32) for k in ("fresh", "resident K x N operand")}
    assert all(r[k] not in ("", None) for r in rows for k in ("matrix_utilisation", "operand_reuse", "l1_bytes_per_kilo_mac", "link_in_utilisation", "dma_in_words_per_descriptor"))
    util = {int(r["m"]): float(r["matrix_utilisation"]) for r in rows if r["residency"] == "fresh"}
    assert all(util[a] < util[b] for a, b in zip(sorted(util), sorted(util)[1:]))      # utilisation grows with M


def test_proxies_are_labelled_in_every_row_and_file():
    for f in ("reduced.csv", "target.csv", "heldout.csv"):
        for r in C(f):
            if "proxy" in r["base"]:
                assert r["set"] == "W-P" and r["proxy"] in ("grouped expert GEMM", "weight-resident FFN", "attention-like")
    assert all(r["proxy"] == "PROXY" for r in C("screening.csv") if r["traffic"].startswith("proxy"))
    man = J("manifest.json")
    assert all("PROXY" in w["what"] for n, w in man["workloads"].items() if "proxy" in n)
    assert open(os.path.join(ROOT, "sim", "models", "l1_sys_traffic.sv")).read().startswith("// BEHAVIOURAL MODEL - NOT HARDWARE")


def test_unit_bench_protocol_pair_seeded_bugs_and_formal():
    u = J("unit.json")
    assert u["runs"] == u["passed"] == 400 and all(r["passed"] for r in u["directed"])
    p = J("protocol", "protocol.json")
    assert p["runs"] == p["passed"] and all(r["cpp_equals_sv"] for r in p["rows"])
    b = J("seeded_bugs.json")
    assert b["bugs"] == b["detected"] >= 10 and all(r["original_passes"] for r in b["rows"])
    f = J("formal", "pe1_4.json")
    assert f["checks"] == f["as_planned"] and f["seeded_bugs_detected"] == len(f["seeded_bugs"]) == b["bugs"]
    assert f["inductive"] >= 10 and f["bounded"] >= 5      # the two kinds are counted apart


def test_stage_lists_stay_inside_the_planned_bounds_and_match_the_manifest():
    m = J("manifest.json")["counts"]
    assert m["S0"] <= 400 and m["S1"] <= 1500 and m["reduced"] <= 400 and m["target"] <= 60 and m["heldout"] <= 40
    assert len(C("screening.csv")) == m["S1"] and len(C("reduced.csv")) == m["reduced"] and len(C("target.csv")) == m["target"] and len(C("heldout.csv")) == m["heldout"]


def test_the_l1_rtl_names_no_product_and_no_engine_parameter():
    a = J("audit.json")
    assert a["passed"] and a["product_words_in_code"] == 0 and a["engine_parameters_named"] == 0 and a["parameters_taken_from_the_pe"] == ["NI", "NO", "WB"]


def test_the_default_subsystem_has_no_l1_rtl_and_historical_configurations_do_not_name_it():
    assert GP.SCHEMA["rtl"]["L1"]["default"] == 0
    for f in ("baseline.yaml", "baseline_target.yaml", "dev.yaml", "pe.yaml", "pe13_candidate.yaml", "pe13_dev.yaml", "proto.yaml", "proto_b8.yaml"):
        raw = yaml.safe_load(open(os.path.join(ROOT, "config", f)))
        assert not any(k.startswith("L1") for k in raw["rtl"]) and GP.load(os.path.join(ROOT, "config", f))["rtl"]["L1"] == 0
    assert GP.load(os.path.join(ROOT, "config", "pe14_candidate.yaml"))["rtl"]["L1"] == 1


def test_illegal_l1_points_are_refused():
    base = GP.load(os.path.join(ROOT, "config", "pe14_dev.yaml"))
    for bad in (dict(L1DEPTH=1000), dict(L1RB=2), dict(L1WF=2), dict(L1MASKG=3), dict(DMA=0, INGQ=0, INGORG=0, DMAO=0)):
        cfg = dict(base, rtl=dict(base["rtl"], **bad))
        with pytest.raises(AssertionError):
            GP.validate(cfg, "illegal")


def test_obligations_have_a_named_check_and_nothing_is_frozen():
    spec = yaml.safe_load(open(os.path.join(ROOT, "spec", "l1_port.yaml")))
    assert spec["status"] == "experimental" and all(o["observed_by"] and o["how"] for o in spec["obligations"]) and len(spec["open_items"]) >= 4
    for f in ("30_l1_memory_subsystem.md", "33_pe1_4_dse.md", "34_pe1_4_acceptance.md"):
        t = open(os.path.join(ROOT, "docs", f)).read().lower()
        assert "frozen" in t
    assert "NOT a frozen design" in open(os.path.join(ROOT, "config", "pe14_candidate.yaml")).read()
    d33 = open(os.path.join(ROOT, "docs", "33_pe1_4_dse.md")).read()
    assert all(h in d33 for h in ("### High-throughput GEMM", "### Small-batch inference", "### Memory-intensive workloads")) and d33.count("What speaks against it") == 3
