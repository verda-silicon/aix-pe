#!/usr/bin/env python3
"""PE-1.3: generic synthesis and path analysis of the read-out engine, the read arbiters, the extended interconnect and their integration
(docs/27_pe1_3_dse.md, docs/19_critical_path_analysis.md).

    python3 synth/pe1_3.py [--quick] [--only prefix]      -> results/pe1_3/synthesis/pe1_3_synth.json, results/pe1_3/synthesis.csv

The generic flow of synth/run.py (the same script, the same gate-equivalent weights) on each block alone and on the wrappers of synth/tops/.
Reported apart: payload storage (bits; flip-flops in this flow whatever an implementation would use), control and metadata flip-flops, gate
equivalents with and without the payload storage, the NAND2 levels of the longest path, and the longest path between named groups of ports
and the registers, MEASURED on the mapped netlist (synth/ingress.py port_depths).
Evidence: SYNTHESIZED to generic gates. Not an area, not a frequency, not a power: no cell library, no memory macro, no wires, no timing.
"""
import csv, json, math, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import run as SR  # noqa: E402
import ingress as ING  # noqa: E402

OUT = os.path.join(ROOT, "results", "pe1_3", "synthesis")
ENG_SRC = ["rtl/dma/l0_dma_out.v", "rtl/dma/l0_ingress_lanes.v"]
RX_SRC = ["rtl/memory/l0_banked_rx.v", "rtl/memory/l0_rarb.v", "rtl/memory/l0_warb.v", "rtl/memory/l0_bank.v"]
G_ENG = (dict(lane_grant=("rq_grant",), response=("rs_valid", "rs_tag", "rs_data"), link_take=("e_take", "eg_take"), l1=("h_ready", "k_valid", "k_id", "k_epoch", "oh_ready", "ok_valid", "ok_id", "ok_epoch"),
              descriptor=("t_valid", "t_base", "t_words", "t_last", "t_glg", "t_g0", "t_l1", "t_id", "ot_valid", "ot_base", "ot_words", "ot_last", "ot_glg", "ot_g0", "ot_l1", "ot_id")),
         dict(lane_request=("rq_valid", "rq_addr", "rq_tag"), link_offer=("e_count", "e_data", "eg_count", "eg_data"), l1_request=("h_valid", "h_addr", "h_words", "h_last", "h_id", "oh_valid", "oh_addr", "oh_words"),
              status=("d_valid", "d_id", "sr_valid", "t_ready", "t_err", "od_done", "ot_ready", "ot_err", "osr_valid")))
G_ARB = (dict(request=("req",), level=("pri",), fire=("fire",)), dict(select=("sel",)))
G_RX = (dict(read_request=("rq_valid", "rq_addr", "rq_tag", "cq_valid", "cq_addr", "cq_tag"), write_request=("wr_valid", "wr_addr", "wr_data", "wr_mask"), levels=("rd_pri", "wr_pri")),
        dict(read_grant=("rq_grant", "cq_grant"), response=("rs_valid", "rs_tag", "rs_data", "cs_valid", "cs_tag", "cs_data"), write_grant=("wr_ready",)))
G_IN = (dict(link_offer=("ig_count", "cfg_pw"), link_data=("ig_data",), lane_grant=("w_grant",), descriptor=("dt_valid", "dt_base", "dt_words")), dict(link_take=("ig_take", "ig_free"), lane_request=("w_valid", "w_addr", "w_data"), status=("dm_done", "dt_ready")))
G_BI = ({**G_IN[0], **{k: v for k, v in G_ENG[0].items() if k not in ("descriptor",)}, "lane_grant": ("w_grant", "rq_grant")}, {**G_IN[1], **G_ENG[1]})


def clog2(x):
    return max(1, math.ceil(math.log2(x)))


def jobs(quick=False):
    J = {}

    def eng(tag, wb, iss, orw, egq=0, nlo=4, what=""):
        p = dict(NB=8, WB=wb, DEPTH=512, AWD=12, NLO=nlo, ISS=iss, ORW=orw, EGQ=egq, NO=nlo, TGW=max(3, clog2(orw)), DQ=2, CQ=4)
        J[f"dmao_{tag}_wb{wb}"] = dict(top="l0_dma_out", sources=ENG_SRC, params=p, params_in_top_only=True, storage=dict(regfile=(orw + egq) * wb * 8), group=["pe1_3"], groups=G_ENG, block="read-out engine",
                                      issue="ordered" if iss == 0 else "tagged", response_words=orw, egress_fifo_words=egq, lanes=nlo, word_bytes=wb,
                                      what=what or f"read-out engine, {'ordered' if iss == 0 else 'tagged'} issue, {nlo} lanes, response store {orw} words" + (f", egress FIFO {egq} words" if egq else "") + f", {wb}-byte words")
    for wb in ((8,) if quick else (8, 64)):
        eng("ordered_q16", wb, 0, 16); eng("tagged_q16", wb, 1, 16)
        if wb == 64 or quick:
            continue
    if not quick:
        for orw in (8, 32, 64):
            eng(f"ordered_q{orw}", 64, 0, orw); eng(f"tagged_q{orw}", 64, 1, orw)
        eng("tagged_q8_fifo8", 64, 1, 8, egq=8); eng("ordered_q16_fifo16", 64, 0, 16, egq=16); eng("tagged_q16_fifo16", 64, 1, 16, egq=16)
        eng("ordered_q8_2lanes", 64, 0, 8, nlo=2); eng("tagged_q8_2lanes", 64, 1, 8, nlo=2); eng("ordered_q4_1lane", 64, 0, 4, nlo=1)
        for iss, n in ((0, "ordered"), (1, "tagged")):      # the issue logic in the form of rtl/dma/l0_dma.v (ASEL = 0): the same function; for the depth comparison of docs/19
            eng(f"{n}_q16", 64, iss, 16)
            j = dict(J[f"dmao_{n}_q16_wb64"]); j["params"] = dict(j["params"], ASEL=0); j["what"] = j["what"] + "; issue logic written as l0_dma writes it (ASEL = 0)"; j["form"] = "as l0_dma"
            J[f"dmao_{n}_q16_wb64_form_of_l0_dma"] = j
        J["l0_dma_wb64"] = dict(top="l0_dma", sources=["rtl/dma/l0_dma.v"], params=dict(NB=8, WB=64, AWD=12, NWL=4, DQ=2, LW=16, MASKG=1), storage=dict(regfile=4 * 512), group=["pe1_3"],
                                groups=(dict(lane_grant=("w_grant",), link_offer=("s_count", "s_data"), descriptor=("t_valid", "t_base", "t_words")), dict(lane_request=("w_valid", "w_addr", "w_data"), link_take=("s_take",), status=("d_valid", "t_ready"))),
                                block="DMA write engine (imported, unchanged)", word_bytes=64, what="rtl/dma/l0_dma.v at the same size (8 banks, 4 lanes, 64-byte words): the reference for the read-out engine's issue path")
        J["egress_fifo_c_q16_wb64"] = dict(top="l0_ingress_lanes", sources=["rtl/dma/l0_ingress_lanes.v"], params=dict(WB=64, QW=16, NI=4, NO=4, STYLE=0, NL=4), storage=dict(regfile=16 * 512), group=["pe1_3"], groups=(ING.GROUPS, ING.ENDS),
                                           block="egress FIFO (candidate C, unchanged)", word_bytes=64, what="candidate C as ordered egress FIFO: 16 words of 64 bytes, 4 words in and out (the PE-1.2 buffer)")
        J["egress_fifo_c_q8_wb64"] = dict(top="l0_ingress_lanes", sources=["rtl/dma/l0_ingress_lanes.v"], params=dict(WB=64, QW=8, NI=4, NO=4, STYLE=0, NL=4), storage=dict(regfile=8 * 512), group=["pe1_3"], groups=(ING.GROUPS, ING.ENDS),
                                          block="egress FIFO (candidate C, unchanged)", word_bytes=64, what="candidate C as ordered egress FIFO: 8 words of 64 bytes")
    for pol, n in ((0, "R0"), (1, "R1"), (2, "R2"), (3, "R3")):
        for nc in ((3,) if quick else (3, 4)):
            J[f"rarb_{n}_c{nc}"] = dict(top="l0_rarb", sources=["rtl/memory/l0_rarb.v", "rtl/memory/l0_warb.v"], params=dict(NC=nc, POL=pol, BND=16, PW=2, AGW=8), params_in_top_only=True, group=["pe1_3"], groups=G_ARB, block="read arbiter (one bank)",
                                        policy=n, what=f"read arbiter of one bank, policy {n}, {nc} clients" + (", bound 16" if pol == 3 else ""))
    if not quick:
        rxp = lambda pol, nx, wb=64: dict(NB=8, WB=wb, DEPTH=4, AWD=5, RLAT=1, TP=1, MAP=0, NRC=2, NL=5, NX=nx, TGW=4, MASKG=1, RDW=0, ARB=0, ACC=1, FIXED=0, NWC=4, NWL=4, WARB=4, WFIX=0, RPOL=pol, RBND=16, WBND=16)
        for pol, n in ((0, "R0"), (1, "R1"), (2, "R2"), (3, "R3")):
            J[f"l0_rx_b8x64_{n}"] = dict(top="l0_banked_rx", sources=RX_SRC, params=rxp(pol, 4), params_in_top_only=True, storage=dict(sram=8 * 4 * 512), group=["pe1_3"], groups=G_RX, block="read interconnect (arbiters, response routing, banks of 4 words)",
                                         policy=n, word_bytes=64, what=f"extended interconnect, 8 banks of 4 words of 64 bytes, 2 clients of 5 lanes + read-out of 4 lanes, read policy {n}, W3 write arbitration")
        J["l0_rx_b8x64_R3_two_clients"] = dict(top="l0_banked_rx", sources=RX_SRC, params=rxp(3, 0), params_in_top_only=True, storage=dict(sram=8 * 4 * 512), group=["pe1_3"], groups=G_RX, block="read interconnect (arbiters, response routing, banks of 4 words)",
                                               policy="R3", word_bytes=64, what="the same without the read-out client (what the third client's lanes and routing cost)")
        J["l0_banked_b8x64_imported"] = dict(top="l0_banked", sources=["rtl/memory/l0_banked.v", "rtl/memory/l0_warb.v", "rtl/memory/l0_bank.v"], params=dict(NB=8, WB=64, DEPTH=4, AWD=5, RLAT=1, TP=1, MAP=0, NRC=2, NL=5, TGW=4, MASKG=1, RDW=0, ARB=0, ACC=1,
                                             FIXED=0, NWC=4, NWL=4, WARB=4, WFIX=0, RARB=0, WBND=16), params_in_top_only=True, storage=dict(sram=8 * 4 * 512), group=["pe1_3"], groups=G_RX, block="read interconnect (arbiters, response routing, banks of 4 words)",
                                             policy="RARB 0", word_bytes=64, what="the imported interconnect l0_banked at the same size (two read clients): the reference for the extended one")
        J["dma_in_c_wb64"] = dict(top="dma_in_c", sources=["synth/tops/dma_in_c.v", "rtl/dma/l0_ingress_lanes.v", "rtl/dma/l0_dma.v"], params=dict(NB=8, WB=64, AWD=12, NWL=4, QW=16, NI=4), params_in_top_only=True, storage=dict(regfile=16 * 512 + 4 * 512),
                                  group=["pe1_3"], groups=G_IN, block="candidate C ingress + DMA write engine", word_bytes=64, what="candidate C ingress (16 words) and the DMA write engine (4 lane registers of 64 bytes), wired as in the top")
        for iss, n in ((0, "ordered"), (1, "tagged")):
            J[f"dma_bidir_{n}_wb64"] = dict(top="dma_bidir", sources=["synth/tops/dma_bidir.v", "synth/tops/dma_in_c.v", "rtl/dma/l0_ingress_lanes.v", "rtl/dma/l0_dma.v", "rtl/dma/l0_dma_out.v"],
                                            params=dict(NB=8, WB=64, DEPTH=512, AWD=12, NWL=4, QW=16, NI=4, ISS=iss, NLO=4, ORW=16, EGQ=0, NO=4, TGW=4), params_in_top_only=True, storage=dict(regfile=16 * 512 + 4 * 512 + 16 * 512), group=["pe1_3"],
                                            groups=G_BI, block="integrated bidirectional DMA", issue=n, word_bytes=64, what=f"both DMA directions without the memory: C ingress + write engine + read-out engine ({n} issue, 16 words)")
        for pol, n in ((0, "R0"), (2, "R2"), (3, "R3")):
            for iss, m in ((0, "ordered"), (1, "tagged")):
                if iss and pol != 3:
                    continue
                J[f"read_path_{n}_{m}_wb8"] = dict(top="l0_read_path", sources=["synth/tops/l0_read_path.v", "rtl/dma/l0_dma_out.v", "rtl/dma/l0_ingress_lanes.v"] + RX_SRC,
                                                   params=dict(NB=8, WB=8, DEPTH=4, AWD=5, RLAT=1, NL=5, RPOL=pol, RBND=16, ISS=iss, NLO=4, ORW=16, EGQ=0, NO=4, TGW=4, NWC=4, NWL=4), params_in_top_only=True, storage=dict(sram=8 * 4 * 64, regfile=16 * 64),
                                                   group=["pe1_3"], groups=({**G_RX[0], **G_ENG[0]}, {**G_RX[1], **G_ENG[1]}), block="read path across the module boundary (interconnect + read-out engine)", policy=n, issue=m, word_bytes=8,
                                                   what=f"interconnect ({n}) with the read-out engine ({m}) as its third client, 8-byte words: the paths that cross the boundary")
        base = dict(SR.JOBS["matrix_subsystem_8x8"])
        J["matrix_subsystem_8x8_pe1_2"] = dict(base, params=dict(base["params"], INGORG=2), group=["pe1_3"], groups=None, block="integrated subsystem at 8x8", word_bytes=8,
                                               what="the integrated matrix / L0 subsystem at 8x8 with candidate C (the PE-1.2 point): the reference for the next row")
        J["matrix_subsystem_8x8_pe1_3"] = dict(base, params=dict(base["params"], INGORG=2, L0RX=1, L0RPOL=3, L0RBND=16, DMAO=1, DOISS=0, DONL=4, DORW=16, DOEGQ=0, DONO=4), storage=dict(base["storage"], regfile=base["storage"]["regfile"] + 16 * 64),
                                               group=["pe1_3"], groups=None, block="integrated subsystem at 8x8", word_bytes=8,
                                               what="the same with the extended interconnect (R3, bound 16) and the read-out engine (ordered, 16 words): the integrated L0 memory subsystem with both DMA directions")
    return J


def main():
    quick = "--quick" in sys.argv
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else ""
    out = os.path.join(ROOT, "build", "pe1_3_synth_quick") if quick else OUT
    os.makedirs(out, exist_ok=True)
    J = {k: v for k, v in jobs(quick).items() if k.startswith(only)}
    SR.JOBS.update(J)
    path = os.path.join(out, "pe1_3_synth.json")
    doc = json.load(open(path)) if os.path.exists(path) and not quick else dict(jobs={})
    rows = []
    for n, j in J.items():
        r = doc["jobs"].get(n)
        if not r or "error" in r or "nand2" not in r:
            r = SR.run(n)
            if j.get("groups") and "nand2" in r:
                ING.GROUPS, ING.ENDS = j["groups"]
                try:
                    r["port_depths"] = ING.port_depths(j)
                except Exception as e:
                    r["port_depths_error"] = str(e)[:200]
            r.update({k: j[k] for k in ("block", "issue", "policy", "response_words", "egress_fifo_words", "lanes", "word_bytes") if k in j})
            doc["jobs"][n] = r
            json.dump(doc, open(path, "w"), indent=1)
        st = j.get("storage", {})
        pay = st.get("regfile", 0) + st.get("sram", 0)
        pd = r.get("port_depths") or {}
        worst = sorted(((v, a, b) for a, d in pd.items() for b, v in d.items() if v is not None), reverse=True)
        row = dict(job=n, block=j["block"], what=j["what"], word_bytes=j.get("word_bytes"), issue=j.get("issue", ""), policy=j.get("policy", ""), response_words=j.get("response_words", ""), egress_fifo_words=j.get("egress_fifo_words", ""),
                   lanes=j.get("lanes", ""), payload_bits=pay, payload_bits_register=st.get("regfile", 0), payload_bits_memory=st.get("sram", 0), flip_flops=r.get("ff"), control_and_metadata_flip_flops=r.get("ff_logic"),
                   nand2=r.get("nand2"), ge_high_with_payload_as_flip_flops=r.get("ge_high"), ge_high_without_payload=r.get("ge_high_logic"), ge_low_without_payload=r.get("ge_low_logic"), depth_nand2=r.get("depth_nand2"),
                   depth_register_to_register=(pd.get("registers") or {}).get("registers"),
                   longest_1=f"{worst[0][1]} -> {worst[0][2]}: {worst[0][0]}" if worst else "", longest_2=f"{worst[1][1]} -> {worst[1][2]}: {worst[1][0]}" if len(worst) > 1 else "", longest_3=f"{worst[2][1]} -> {worst[2][2]}: {worst[2][0]}" if len(worst) > 2 else "",
                   runtime_s=r.get("runtime_s"), evidence="SYNTHESIZED (generic gates)" if "ge_high" in r else f"FAILED: {r.get('error')}")
        for a, b in (("lane_grant", "registers"), ("registers", "lane_request"), ("response", "registers"), ("link_take", "registers"), ("registers", "link_offer"), ("read_request", "read_grant"), ("read_request", "registers"), ("registers", "response"),
                     ("write_request", "write_grant"), ("request", "select"), ("lane_grant", "link_take"), ("link_take", "lane_request"), ("lane_grant", "lane_request")):
            row[f"depth_{a}_to_{b}"] = (pd.get(a) or {}).get(b, "")
        rows.append(row)
        print(n, {k: row[k] for k in ("payload_bits", "control_and_metadata_flip_flops", "ge_high_without_payload", "depth_nand2", "depth_register_to_register", "longest_1")}, flush=True)
    doc.update(tool=__import__("subprocess").run(["yosys", "-V"], capture_output=True, text=True).stdout.strip(), evidence="SYNTHESIZED (generic gates: no cell library, no memory macro, no wires, no timing); port-group depths MEASURED on the mapped netlist")
    json.dump(doc, open(path, "w"), indent=1)
    if not only:
        with open(os.path.join(ROOT, "results", "pe1_3", "synthesis.csv") if not quick else os.path.join(out, "synthesis.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    return 1 if any(r["nand2"] is None for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
