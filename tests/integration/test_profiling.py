"""The artifact set of an experiment is complete, consistent with the simulation, and generated from it (docs/07_performance_counters.md)."""
import csv, gzip, json, os, tempfile

import pytest

from conftest import ROOT, WLDIR
import experiment as EX, workload as WL

FILES = {"config.yaml", "manifest.json", "summary.json", "counters.json", "tile_metrics.csv", "events.jsonl.gz", "perfetto.json", "simulation.log"}
TRACKS = ["DMA", "L0 bank", "Operand loading", "Matrix partition 0", "Matrix partition 1", "Accumulator drain", "Converter", "Result FIFO", "Writeback", "Vector", "Dependency stall"]


@pytest.mark.parametrize("name", ["split_bursty_link_credits_w2", "dependency_chain_w3", "full_resident_a_eight_banks_w2"])
def test_artifact_set(name):
    out = tempfile.mkdtemp()
    r = EX.run(name, os.path.join(WLDIR, name + ".json.gz"), out=out)
    d = os.path.join(out, name)
    w = WL.load(os.path.join(WLDIR, name + ".json.gz"))
    assert r["passed"] and set(os.listdir(d)) == FILES
    man, s = json.load(open(os.path.join(d, "manifest.json"))), json.load(open(os.path.join(d, "summary.json")))
    cnt = {k: v["value"] for k, v in json.load(open(os.path.join(d, "counters.json")))["counters"].items()}
    assert man["evidence"] == "RTL-SIMULATED" and man["reproduces_recorded_cycles"] is True and man["cycles"] == cnt["cycles"] == s["cycles"]
    assert all(EX.classify(k) is not None for k in cnt)      # every counter has exactly one catalog entry
    # tile metrics against the workload and the counters
    tm = list(csv.DictReader(open(os.path.join(d, "tile_metrics.csv"))))
    assert len(tm) == len(w["tiles"]) == cnt["tiles"]
    assert sum(int(t["useful_macs"]) for t in tm) == cnt["macs_p0"] + cnt["macs_p1"] == s["matrix"]["useful_mac_operations"]
    assert max(int(t["completion_cycle"]) for t in tm) == cnt["cycles"]
    for t in tm:
        assert int(t["accepted_cycle"]) <= int(t["first_product_cycle"]) <= int(t["last_product_cycle"]) < int(t["first_drain_cycle"]) + int(t["M"]) + int(t["K"]) and int(t["last_drain_cycle"]) < int(t["completion_cycle"])
    hw = w["hardware"]
    assert s["matrix"]["matrix_utilization"] == round(s["matrix"]["useful_mac_operations"] / (hw["R"] * hw["C"] * cnt["cycles"]), 5)
    assert s["memory"]["l0_write_bytes"] == sum(cnt[f"l0_bank{b}_writes"] for b in range(hw["L0NB"])) * hw["L0WB"]
    assert s["memory"]["final_memory_mismatches"] == 0 and s["memory"]["same_cycle_read_write_hazards"] == 0
    # events: one line per event and transaction; the tile completions are there
    ev = [json.loads(l) for l in gzip.open(os.path.join(d, "events.jsonl.gz"), "rt")]
    assert sum(1 for e in ev if e["type"] == "event" and e["event"] == "complete") == len(tm)
    assert sum(1 for e in ev if e["type"] == "dma_transfer") == cnt["dma_transfers"] and sum(1 for e in ev if e["type"] == "vector_operation") == cnt["gvu_operations"]
    assert sum(1 for e in ev if e["type"] == "l0_write" and e["client"] == "result") == cnt["wbk_rows"] and sum(1 for e in ev if e["type"] == "operand_beat") == cnt["transactions"]
    # Perfetto: the tracks of the brief, slices inside the run, row drains equal to the counter
    tr = json.load(open(os.path.join(d, "perfetto.json")))["traceEvents"]
    names = [e["args"]["name"] for e in tr if e["ph"] == "M" and e["name"] == "thread_name"]
    for need in TRACKS:
        if need == "Dependency stall" and not cnt["wait_dependency_cycles_p0"] + cnt["wait_dependency_cycles_p1"]:
            continue
        if need == "Matrix partition 1" and not cnt["macs_p1"]:
            continue
        assert any(need in n for n in names), need
    assert all(0 < e["ts"] and e["ts"] + e["dur"] <= cnt["sim_cycles"] + 1 for e in tr if e["ph"] == "X")
    tid = {(e["pid"], e["tid"]): e["args"]["name"] for e in tr if e["ph"] == "M" and e["name"] == "thread_name"}
    assert sum(e["dur"] for e in tr if e["ph"] == "X" and tid[(e["pid"], e["tid"])].startswith("Converter (")) == cnt["drain_cycles"]
    for b in range(hw["L0NB"]):
        assert sum(e["dur"] for e in tr if e["ph"] == "X" and tid[(e["pid"], e["tid"])] == f"L0 bank {b}: write") == cnt[f"l0_bank{b}_writes"]
    if cnt["wait_dependency_cycles_p0"]:
        assert sum(e["dur"] for e in tr if e["ph"] == "X" and tid[(e["pid"], e["tid"])] == "Dependency stall, partition 0") == cnt["wait_dependency_cycles_p0"]


def test_waveform_is_optional_and_does_not_change_the_run():
    out = tempfile.mkdtemp()
    name = "full_fresh_unary_w1"
    EX.run(name, os.path.join(WLDIR, name + ".json.gz"), out=out, waves=True)      # asserts equal counters with and without tracing
    f = os.path.join(out, name, "waveform.fst")
    assert os.path.getsize(f) > 10000
