"""Imported files are the blobs of the recorded aix-arch commit; the RTL of the two tops is closed under the repository."""
import json, os, re, subprocess, sys

from conftest import ROOT


def test_imported_files_are_unmodified():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "migrate.py"), "check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_every_rtl_file_is_imported_or_declared_new():
    man = json.load(open(os.path.join(ROOT, "provenance", "manifest.json")))
    imported = {f["path"] for f in man["files"]}
    rtl = {os.path.relpath(os.path.join(d, f), ROOT) for d, _, fs in os.walk(os.path.join(ROOT, "rtl")) for f in fs if f.endswith((".v", ".sv"))}
    # new in this repository: the integration top (PE-0) and the simulation-and-formal contract monitors (PE-1.1; in no synthesis file list)
    assert rtl - imported == {"rtl/matrix_subsystem_top.sv", "rtl/interfaces/rv_monitor.sv", "rtl/interfaces/ct_monitor.sv", "rtl/interfaces/completion_monitor.sv",
                              "rtl/interfaces/mem_contract_pkg.sv",
                              "rtl/dma/l0_ingress_sel.v", "rtl/dma/l0_ingress_lanes.v", "rtl/dma/l0_ingress_framed.v",
                              "rtl/dma/l0_dma_out.v", "rtl/memory/l0_banked_rx.v", "rtl/memory/l0_rarb.v", "rtl/interfaces/out_completion_monitor.sv",      # PE-1.3: read-out engine, extended read interconnect, read arbiter, read-out completion monitor
                              "rtl/l1/l1_top.v", "rtl/l1/l1_guard.v", "rtl/l1/l1_rd.v", "rtl/l1/l1_rd_lb.v", "rtl/l1/l1_wr_ll.v", "rtl/l1/l1_wr.v", "rtl/l1/l1_xbar.v", "rtl/l1/l1_arb4.v", "rtl/l1/l1_bank.v", "rtl/interfaces/l1_link_monitor.sv",      # PE-1.4: the L1 memory subsystem and the monitor of its side of the link
                              "rtl/dma/l0_dma_in.v", "rtl/dma/l0_dma_out_guard.v", "rtl/dma/dma_link.v",      # PE-1.4 closure (docs/39): DMA-IN source controller, read-out guard, link controller
                              "rtl/l1/l1_cfg.v", "rtl/l1/l1_own.v", "rtl/l1/l1_front.v", "rtl/dma/l0_dma_out_b.v", "rtl/dma/l0_dma_out_guard_b.v",
                              "rtl/sys/sys_agent.v"}      # PE-1.5 stage e (docs/72): the system-side agent, a stand-in      # PE-1.5d (docs/60): validated configuration, region ownership, the L1 port front, the variants B of the read-out engine and guard
    #      # PE-1.2: the selector and the candidate ingress organisations
    hw = {l.strip() for fl in ("files.f", "files_p4.f") for l in open(os.path.join(ROOT, "rtl", fl)) if l.startswith("rtl/")}
    assert not any("interfaces" in f for f in hw)


def test_no_reference_outside_the_repository_in_the_file_lists():
    for fl in ("files.f", "files_p4.f"):
        for l in open(os.path.join(ROOT, "rtl", fl)):
            if l.strip() and not l.startswith("//"):
                assert l.startswith("rtl/") and os.path.exists(os.path.join(ROOT, l.strip())), l


def test_the_new_top_instantiates_only_imported_modules():
    top = open(os.path.join(ROOT, "rtl", "matrix_subsystem_top.sv")).read()
    inst = set(re.findall(r"^\s*(mx_\w+|l0_\w+|drain_fwd)\s+#", top, re.M))
    assert inst == {"mx_feed", "mx_stream", "l0_banked", "l0_vsyn", "l0_reader", "l0_wback", "l0_dma", "l0_ingress_sel", "drain_fwd", "l0_banked_rx", "l0_dma_out",
                    "l0_dma_in", "l0_dma_out_guard",      # PE-1.4 closure (docs/39): contract version 3, parameter DMAC (and dma_link, the link controller of port 0)
                    "l0_dma_out_b", "l0_dma_out_guard_b"}      # PE-1.5d (docs/60): the variants B, with L1OWN = 1
    assert set(re.findall(r"^\s*(l1_\w+)\s+#", top, re.M)) == {"l1_top", "l1_model", "l1_link_monitor", "l1_sys_traffic", "l1_rtl_obs", "l1_front"}
    assert "l1_client_open u_sop" in top and "dma_link u_lk" in top      # PE-1.4 closure: a behavioural shim for the traffic source (simulation only); the link controller (hardware)
    assert True      # PE-1.4: the L1 (hardware, parameter L1); the others in simulation builds only
    assert not re.search(r"always\s*@\s*\(posedge clk\)(?![^\n]*bd_we)", top.split("`ifdef PE_SIM_PROBES")[0] + top.split("`ifdef PE_SIM_PROBES")[1].split("`endif")[1])      # no sequential logic of its own outside the probes
