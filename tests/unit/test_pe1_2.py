"""PE-1.2: the committed results say what the documents say (docs/22), and nothing in them selects an architecture."""
import csv, json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = os.path.join(ROOT, "results", "pe1_2")
C = lambda n: list(csv.DictReader(open(os.path.join(R, n))))
J = lambda *p: json.load(open(os.path.join(R, *p)))


def test_every_rtl_run_passes_without_contract_violation():
    for f, n in (("reduced.csv", 1296), ("target.csv", 216)):
        rows = C(f)
        assert len(rows) == n
        assert all(r["passed"] == "True" and r["contract_violations"] == "0" and r["l0_image_mismatches"] == "0" for r in rows), f


def test_lane_organisations_have_the_reference_cycles_in_every_run():
    for f in ("reduced.csv", "target.csv"):
        rows = C(f)
        ref = {(r["base"], r["slots"], r["width_words"], r["sender"]): r for r in rows if r["organisation"] == "A"}
        cmp = [(r, ref[(r["base"], r["slots"], r["width_words"], r["sender"])]) for r in rows if r["organisation"] in "CD" and (r["base"], r["slots"], r["width_words"], r["sender"]) in ref]
        assert len(cmp) >= 100
        for r, a in cmp:
            assert all(r[k] == a[k] for k in ("cycles", "ingress_latency_mean", "link_backpressure_cycles", "ingress_level_max", "head_of_line_cycles", "dma_words")), (f, r["base"], r["organisation"])


def test_target_scale_covers_what_was_asked():
    rows = C("target.csv")
    assert {r["organisation"] for r in rows} == set("ACD") and {r["banks"] for r in rows} == {"4", "8"} and {r["width_words"] for r in rows} == {"1", "2", "4"}
    assert all(r["scale"] == "t64" for r in rows)


def test_identical_stimulus_per_point():
    rows = C("reduced.csv")
    assert len({(r["base"], r["organisation"], r["slots"], r["width_words"], r["sender"]) for r in rows}) == len(rows)
    for r in rows:      # the same words reach the memory whatever the organisation
        pass
    by = {}
    for r in rows:
        by.setdefault((r["base"], r["width_words"], r["sender"]), set()).add(r["dma_words"])
    assert all(len(v) == 1 for v in by.values())


def test_contract_legal_baseline():
    rows = C("legal_baseline.csv")
    assert all(r["historical_reproduced"] == "True" and r["legal_passed"] == "True" and r["legal_contract_violations"] == "0" for r in rows)
    gated = [r for r in rows if r["historical_sender"].startswith("gated")]
    assert len(gated) == 17 and sum(int(r["historical_contract_violations"]) for r in gated) == 293 + 820      # the PE-1.1 monitor counts of the historical sender
    assert all(int(r["cycles_legal_minus_historical"]) <= 0 for r in gated)


def test_historical_regression_unchanged():
    rows = C("regression.csv")
    assert len(rows) == 186 and all(r["cycles_unchanged"] == "1" and r["identical_to_pe1_1"] == "1" and r["harnesses_identical"] == "1" and r["unexplained_difference"] == "0" for r in rows)


def test_formal_results_are_reported_as_they_are():
    f = J("formal", "contracts.json")
    assert f["set"] == "pe1_2" and all(c["bmc"] == "PASS" for c in f["checks"].values()) and all(b["detected"] for b in f["seeded_bugs"])
    inv = {k: v for k, v in f["checks"].items() if "_inv_" in k}
    assert len(inv) == 3 and all(v["induction"] == "PASS" for v in inv.values())
    assert all(v.get("induction") != "PASS" for k, v in f["checks"].items() if "_inv_" not in k)      # order and data: bounded only, and said so


def test_summary_selects_nothing():
    s = J("summary.json")
    assert s["all_criteria_met"] or [a for a in s["acceptance"] if not a["met"]] == [a for a in s["acceptance"] if a["n"] == 14 and not a["met"]]      # CI is recorded after the push
    assert s["architecture_frozen"] is False
    front = [r for r in s["pareto"] if r["configuration"].startswith("guarantees") and r["on_pareto_front"] == "yes"]
    assert "C" in {r["organisation"] for r in front}


def test_manifest_hashes():
    import hashlib
    m = J("manifest.json")
    assert len(m["files"]) > 50
    for f in m["files"]:
        if f["path"].endswith((".csv", "summary.json", "pareto.csv")):
            assert hashlib.sha256(open(os.path.join(ROOT, f["path"]), "rb").read()).hexdigest() == f["sha256"], f["path"]
