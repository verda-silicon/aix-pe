#!/usr/bin/env python3
"""PE-1.4 closure: generic synthesis of the closure's modules and of the alternative channel organisations (docs/43, docs/37 packages O1, O2, E5).

    python3 synth/pe1_4c.py [--only prefix]      -> results/pe1_4_closure/synthesis/pe1_4c_synth.json, results/pe1_4_closure/synthesis.csv

The flow, the gate-equivalent weights and the path analysis are those of synth/pe1_4.py (which is not changed, and whose results in results/pe1_4/
are not written). A reference job here is the same module with the same parameters as the PE-1.4 job of that name, run again on the files as they
are now (the channels gained a flush input), so that an alternative is compared with a reference of the same day and the same files.
Evidence: SYNTHESIZED to generic gates. Not an area, not a frequency, not a power.
"""
import csv, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import run as SR  # noqa: E402
import ingress as ING  # noqa: E402
import pe1_4 as S4  # noqa: E402

OUT = os.path.join(ROOT, "results", "pe1_4_closure", "synthesis")
G_GD = (dict(request=("rq_valid", "rq_addr", "rq_words", "rq_last", "wq_valid", "wq_addr", "wq_words", "wq_last", "wq_id", "wq_epoch"), flush=("fl_req",), window=("cfg_wlo", "cfg_whi"), channel_ready=("c_rq_ready", "c_wq_ready", "k_valid")),
        dict(to_channel=("c_rq_valid", "c_wq_valid", "flush"), refusal=("rq_err", "rq_code", "wq_err", "wq_code"), ready=("rq_ready", "wq_ready"), state=("fl_done", "p_epoch")))
G_DI = (dict(descriptor=("t_valid", "t_base", "t_words", "t_last", "t_glg", "t_g0", "t_l1", "t_id"), l1_ready=("rq_ready", "rq_err"), stream=("s_count", "s_data"), lane_grant=("w_grant",), link=("link_up", "lkab"), window=("cfg_wlo", "cfg_whi"), outcome_ready=("c_ready",)),
        dict(refusal=("t_ready", "t_err", "t_code"), l1_request=("rq_valid", "rq_addr", "rq_words", "rq_last"), stream_take=("s_take",), lane_request=("w_valid", "w_addr", "w_data", "w_mask"), outcome=("c_valid", "c_id", "c_status", "d_valid")))


ORGS = {0: 'reference channels', 3: 'ORG = 3 (lane-banked read store, lane-local write stores)', 1: 'ORG = 1 (lane-banked read store, reference write channel)', 2: 'ORG = 2 (reference read channel, lane-local write stores)'}


def jobs():
    J = {}

    def rd(tag, wb, alt, nlr=4, rb=16, rq=4, ni=4):
        mod, src = ("l1_rd_lb", "rtl/l1/l1_rd_lb.v") if alt else ("l1_rd", "rtl/l1/l1_rd.v")
        J[f"{mod}_{tag}_wb{wb}"] = dict(top=mod, sources=[src], params=dict(WB=wb, NI=ni, NLR=nlr, RQ=rq, RB=rb, AW=15), params_in_top_only=True, storage=dict(regfile=rb * wb * 8), group=["pe1_4c"], groups=S4.G_RD,
                                        block="read channel, lane-banked store (alternative)" if alt else "read channel (reference)", lanes=nlr, buffer_words=rb, outstanding=rq, link_words=ni, word_bytes=wb,
                                        what=f"read channel, {'LANE-BANKED store' if alt else 'reference'}: {nlr} lanes, store {rb} words, {rq} requests, link {ni} words, {wb}-byte words")

    def wr(tag, wb, alt, nlw=4, wf=16, wq=4, no=4):
        mod, src = ("l1_wr_ll", "rtl/l1/l1_wr_ll.v") if alt else ("l1_wr", "rtl/l1/l1_wr.v")
        if alt and not os.path.exists(os.path.join(ROOT, src)):
            return
        J[f"{mod}_{tag}_wb{wb}"] = dict(top=mod, sources=[src], params=dict(WB=wb, NO=no, NLW=nlw, WQ=wq, WF=wf, AW=15, MASKG=1), params_in_top_only=True, storage=dict(regfile=(wf + (0 if alt else nlw)) * wb * 8), group=["pe1_4c"], groups=S4.G_WR,
                                        block="write channel, lane-local stores (alternative)" if alt else "write channel (reference)", lanes=nlw, buffer_words=wf, outstanding=wq, link_words=no, word_bytes=wb,
                                        what=f"write channel, {'LANE-LOCAL stores' if alt else 'reference'}: {nlw} lanes, receive store {wf} words, {wq} requests, link {no} words, {wb}-byte words")

    for alt in (0, 1):
        for wb in (64, 8):
            rd("centre", wb, alt); wr("centre", wb, alt)
        for rb in (4, 8, 32):
            rd(f"store{rb}", 64, alt, rb=rb); wr(f"fifo{rb}", 64, alt, wf=rb)
        rd("8lanes_link8", 64, alt, nlr=8, ni=8); wr("8lanes_link8", 64, alt, nlw=8, no=8)
        rd("2lanes_link2", 64, alt, nlr=2, ni=2, rb=8); wr("2lanes_link2", 64, alt, nlw=2, no=2, wf=8)
    # the L1 with its channels in both organisations (port contract version 2; banks of 4 words: the bank depth does not enter the logic)
    for org in (0, 3, 1, 2):
        for np_, tp in (((1, 1), (2, 1), (2, 0)) if org in (0, 3) else ((2, 1), (2, 0))):
            J[f"l1_top_org{org}_np{np_}_tp{tp}_wb64"] = dict(top="l1_top", sources=S4.TOP, params=dict(NB=8, DEPTH=4, WB=64, MASKG=1, TP=tp, RLAT=1, NP=np_, NI=4, NO=4, NLR=4, NLW=4, RQ=4, WQ=4, RB=16, WF=16, POL=1, BND=16, CV=2, ORG=org),
                                                             params_in_top_only=True, storage=dict(sram=8 * 4 * 64 * 8, regfile=np_ * (16 + 16 + (0 if org & 2 else 4)) * 64 * 8), group=["pe1_4c"], groups=S4.G_TOP,
                                                             block="L1 subsystem, version 2, " + ({3: "both alternative organisations (ORG = 3)", 1: "lane-banked read store only (ORG = 1)", 2: "lane-local write stores only (ORG = 2)"}[org] if org else "reference organisation"), lanes=4, buffer_words=16, word_bytes=64,
                                                             what=f"L1 subsystem under port contract version 2, {ORGS[org]}: {np_} port(s), 8 banks ({'1R1W' if tp else '1RW'}), centre channel sizes, policy R1")
    # the closure's own modules (cost accounting, package E5)
    J["l1_guard_wq4_wb64"] = dict(top="l1_guard", sources=["rtl/l1/l1_guard.v"], params=dict(WB=64, AW=15, CAPW=32768, MASKG=1, RLAT=1, WQ=4), params_in_top_only=True, storage={}, group=["pe1_4c"], groups=G_GD, block="port guard (closure)",
                                  outstanding=4, word_bytes=64, what="port guard of one L1 port: validation, window, flush state, epoch, 4 outstanding write identifiers; 64-byte words")
    J["l1_guard_wq16_wb64"] = dict(J["l1_guard_wq4_wb64"], params=dict(WB=64, AW=15, CAPW=32768, MASKG=1, RLAT=2, WQ=16), outstanding=16, what="port guard: 16 outstanding write identifiers, read latency 2; 64-byte words")
    for oq, dq in ((1, 4), (2, 4), (4, 8)):
        J[f"l0_dma_in_oq{oq}_dq{dq}_wb64"] = dict(top="l0_dma_in", sources=["rtl/dma/l0_dma_in.v"], params=dict(NB=8, WB=64, DEPTH=512, AWD=12, NWL=4, DQ=dq, OQ=oq, LW=16, MASKG=1, IDW=8, WAW=15), params_in_top_only=True,
                                                  storage=dict(regfile=4 * 64 * 8), group=["pe1_4c"], groups=G_DI, block="DMA-IN source controller and write engine (closure)", lanes=4, outstanding=dq, word_bytes=64,
                                                  what=f"DMA-IN controller: table of {dq}, {oq} issued, 4 write lanes of 64-byte words (the lanes are the payload)")
    J["l0_dma_reference_wb64"] = dict(top="l0_dma", sources=["rtl/dma/l0_dma.v"], params=dict(NB=8, WB=64, AWD=12, NWL=4, DQ=2, LW=16, MASKG=1), params_in_top_only=True, storage=dict(regfile=4 * 64 * 8), group=["pe1_4c"], block="DMA-IN write engine of versions 1 / 2 (imported; for comparison)",
                                      lanes=4, outstanding=2, word_bytes=64, what="l0_dma.v (imported, unchanged): 4 write lanes of 64-byte words, queue of 2; no identifier, no mask, no L1 request")
    J["l0_dma_out_guard_nt6"] = dict(top="l0_dma_out_guard", sources=["rtl/dma/l0_dma_out_guard.v"], params=dict(NB=8, WB=64, DEPTH=512, AWD=12, LW=16, MASKG=1, IDW=8, WAW=15, NT=6), params_in_top_only=True, storage={}, group=["pe1_4c"],
                                     block="read-out guard (closure)", outstanding=6, word_bytes=64, what="read-out guard: validation, 6 outstanding identifiers, outcomes")
    J["dma_link"] = dict(top="dma_link", sources=["rtl/dma/dma_link.v"], params={}, params_in_top_only=True, storage={}, group=["pe1_4c"], block="link controller (closure)", what="link controller of the PE's L1 port")
    return J


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else ""
    os.makedirs(OUT, exist_ok=True)
    J = {k: v for k, v in jobs().items() if k.startswith(only)}
    SR.JOBS.update(J)
    path = os.path.join(OUT, "pe1_4c_synth.json")
    doc = json.load(open(path)) if os.path.exists(path) else dict(jobs={})
    rows = []
    for n, j in J.items():
        r = doc["jobs"].get(n)
        if not r or "error" in r or "nand2" not in r or "--again" in sys.argv:
            r = SR.run(n)
            if j.get("groups") and "nand2" in r and r["nand2"] <= S4.PD_MAX:
                ING.GROUPS, ING.ENDS = j["groups"]
                try:
                    r["port_depths"] = ING.port_depths(j)
                except Exception as e:
                    r["port_depths_error"] = str(e)[:200]
            doc["jobs"][n] = r
            json.dump(doc, open(path, "w"), indent=1)
        st = j.get("storage", {}); pd = r.get("port_depths") or {}
        worst = sorted(((v, a, b) for a, d in pd.items() for b, v in d.items() if v is not None), reverse=True)
        rows.append(dict(job=n, block=j["block"], what=j["what"], word_bytes=j.get("word_bytes", ""), lanes=j.get("lanes", ""), buffer_words=j.get("buffer_words", ""), outstanding=j.get("outstanding", ""), link_words=j.get("link_words", ""),
                         payload_bits_register=st.get("regfile", 0), flip_flops=r.get("ff"), control_and_metadata_flip_flops=r.get("ff_logic"), nand2=r.get("nand2"), ge_high_with_payload_as_flip_flops=r.get("ge_high"),
                         ge_high_without_payload=r.get("ge_high_logic"), ge_low_without_payload=r.get("ge_low_logic"), depth_nand2=r.get("depth_nand2"), depth_register_to_register=(pd.get("registers") or {}).get("registers"),
                         longest_1=f"{worst[0][1]} -> {worst[0][2]}: {worst[0][0]}" if worst else "", longest_2=f"{worst[1][1]} -> {worst[1][2]}: {worst[1][0]}" if len(worst) > 1 else "",
                         longest_3=f"{worst[2][1]} -> {worst[2][2]}: {worst[2][0]}" if len(worst) > 2 else "", runtime_s=r.get("runtime_s"), evidence="SYNTHESIZED (generic gates)" if "ge_high" in r else f"FAILED: {r.get('error')}"))
        print(n, {k: rows[-1][k] for k in ("control_and_metadata_flip_flops", "ge_high_without_payload", "depth_nand2", "depth_register_to_register", "longest_1")}, flush=True)
    doc.update(tool=subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip(), evidence="SYNTHESIZED (generic gates: no cell library, no memory macro, no wires, no timing); port-group depths MEASURED on the mapped netlist")
    json.dump(doc, open(path, "w"), indent=1)
    if not only:
        with open(os.path.join(ROOT, "results", "pe1_4_closure", "synthesis.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    bad = [r["job"] for r in rows if r["nand2"] is None]
    print(f"synthesis (closure): {len(rows)} jobs, {len(bad)} failed {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
