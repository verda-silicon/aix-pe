"""Ready / valid, count / take and completion rules on the RTL (docs/15, docs/18): the monitors of rtl/interfaces bound in the simulation
top see no violation on real workloads, and they do see seeded violations. Needs verilator and cmake."""
import os, tempfile

import pytest

from conftest import ROOT
import pe_run as P

WL = os.path.join(ROOT, "tests", "workloads")
ACTIVE = ["reader_to_feeder_beat", "engine_to_result_fifo_p0", "result_fifo_to_writer", "write_lanes_client0_result_writer", "write_lanes_client1", "read_lanes_feeder", "dma_source_stream_consumer", "dma_descriptor_completion", "dma_descriptors"]


@pytest.mark.parametrize("name", ["full_fresh_width_limited_link_w2", "split_bursty_link_credits_w2", "dependency_chain_w3", "full_fresh_injected_stalls_w3", "baseline_16x16_full_fresh_binary_d256"])
def test_no_violation_on_real_workloads(name):
    r = P.run_cpp(os.path.join(WL, name + ".json.gz"), tempfile.mkdtemp())
    assert r["ok"] and len(r["proto"]) == 18
    assert all(v["violations"] == 0 for v in r["proto"].values()), {k: v for k, v in r["proto"].items() if v["violations"]}
    assert all(r["proto"][k]["count"] > 0 for k in ACTIVE)                      # the monitors saw traffic on the channels this workload uses
    assert r["proto"]["dma_descriptor_completion"]["count"] == r["cnt"]["dma_transfers"]
    assert r["proto"]["write_lanes_client0_result_writer"]["count"] == r["cnt"]["wbk_words"] and r["proto"]["write_lanes_client1"]["count"] == r["cnt"]["dma_words"]
    assert r["proto"]["result_fifo_to_writer"]["count"] == r["cnt"]["wbk_rows"]


SEEDED = [  # (workload, RTL file, old, new, what, the monitor that must fire)
    ("full_fresh_width_limited_link_w2", "rtl/dma/l0_ingress.v", "  wire [IW-1:0] lim = (i_count < cfg_pw) ? i_count : cfg_pw;", "  wire [IW-1:0] lim = i_count;", "ingress accepts beyond the physical width", "link_to_ingress_consumer", dict(lkover=1)),
    ("full_fresh_unary_w1", "rtl/dma/l0_dma.v", "      else if (w_grant[i]) lv[i] <= 1'b0;", "      else if (w_grant[i] || (lv[i] && s_count == 0)) lv[i] <= 1'b0;", "a DMA write lane withdraws its request without a grant", "write_lanes_client1", {}),
    ("full_fresh_unary_w1", "rtl/dma/l0_dma.v", "wire done_now = act && (left == 0) && ((lv & ~w_grant) == {NWL{1'b0}});", "wire done_now = act && (left == 0);", "completion before the last word is committed", "dma_descriptor_completion", {}),
]


@pytest.mark.parametrize("case", SEEDED, ids=[c[4].replace(" ", "_") for c in SEEDED])
def test_monitors_see_seeded_violations(case):
    wl, fn, old, new, what, mon, opt = case
    text = open(os.path.join(ROOT, fn)).read()
    assert text.count(old) == 1
    ov = os.path.join(P.BUILD, "overlay", "mon_" + what.replace(" ", "_"))
    os.makedirs(ov, exist_ok=True)
    dst = os.path.join(ov, os.path.basename(fn))
    if not os.path.exists(dst) or open(dst).read() != text.replace(old, new):
        open(dst, "w").write(text.replace(old, new))
    r = P.run_cpp(os.path.join(WL, wl + ".json.gz"), tempfile.mkdtemp(), overlay=ov, extra=[x for k, v in opt.items() for x in ("--opt", f"{k}={v}")])
    assert r["proto"][mon]["violations"] > 0, (what, {k: v for k, v in r["proto"].items() if v["violations"]}, r["errors"][:2])
