#!/usr/bin/env python3
"""PE-1.4: generic synthesis and path analysis of the L1 memory subsystem (docs/33_pe1_4_dse.md).

    python3 synth/pe1_4.py [--quick] [--only prefix]      -> results/pe1_4/synthesis/pe1_4_synth.json, results/pe1_4/synthesis.csv

The generic flow of synth/run.py (the same script, the same gate-equivalent weights) on each new module alone, on the L1 with small banks
and on the integrated subsystem. Reported apart: payload storage (bits; flip-flops in this flow whatever an implementation would use; the
banks are a macro boundary and their bits are never counted as logic), control and metadata flip-flops, gate equivalents with and without
the payload storage, the NAND2 levels of the longest path, and the longest path between named groups of ports and the registers, MEASURED
on the mapped netlist (synth/ingress.py port_depths).
Evidence: SYNTHESIZED to generic gates. Not an area, not a frequency, not a power: no cell library, no memory macro, no wires, no timing.
"""
import csv, json, math, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import run as SR  # noqa: E402
import ingress as ING  # noqa: E402

OUT = os.path.join(ROOT, "results", "pe1_4", "synthesis")
ARB = ["rtl/memory/l0_rarb.v", "rtl/memory/l0_warb.v", "rtl/l1/l1_arb4.v"]
XB = ["rtl/l1/l1_xbar.v", "rtl/l1/l1_bank.v"] + ARB
TOP = ["rtl/l1/l1_top.v", "rtl/l1/l1_guard.v", "rtl/l1/l1_rd.v", "rtl/l1/l1_rd_lb.v", "rtl/l1/l1_wr_ll.v", "rtl/l1/l1_wr.v"] + XB
G_RD = (dict(request=("rq_valid", "rq_addr", "rq_words", "rq_last"), lane_grant=("lq_grant",), response=("ls_valid", "ls_tag", "ls_data"), link_take=("ig_take",), limits=("cfg_iw", "cfg_rmax")),
        dict(lane_request=("lq_valid", "lq_addr", "lq_tag"), link_offer=("ig_count", "ig_data"), ready=("rq_ready",)))
G_WR = (dict(request=("wq_valid", "wq_addr", "wq_words", "wq_last", "wq_id", "wq_epoch"), link_offer=("eg_count", "eg_data"), lane_grant=("lw_grant",), limits=("cfg_ew", "cfg_wmax")),
        dict(link_take=("eg_take",), lane_request=("lw_valid", "lw_addr", "lw_data", "lw_mask", "lw_first"), acknowledgment=("k_valid", "k_id", "k_epoch"), ready=("wq_ready",)))
G_XB = (dict(read_request=("rq_valid", "rq_addr", "rq_tag"), write_request=("wr_valid", "wr_addr", "wr_data", "wr_mask", "wr_first"), levels=("cfg_pri",)),
        dict(read_grant=("rq_grant",), response=("rs_valid", "rs_tag", "rs_data"), write_grant=("wr_grant",)))
G_TOP = (dict(request=("rq_valid", "rq_addr", "rq_words", "rq_last", "wq_valid", "wq_addr", "wq_words", "wq_last", "wq_id", "wq_epoch"), link_in=("ig_take", "eg_count", "eg_data"), limits=("cfg_iw", "cfg_ew", "cfg_rmax", "cfg_wmax", "cfg_pri")),
         dict(link_out=("ig_count", "ig_data", "eg_take"), acknowledgment=("k_valid", "k_id", "k_epoch"), ready=("rq_ready", "wq_ready")))
G_ARB = (dict(request=("req",), level=("pri",), fire=("fire",)), dict(select=("sel",)))
PD_MAX = 150000      # NAND2-equivalent cells up to which the port-group depths are measured (above: the overall depth of the synthesis report only)


def clog2(x):
    return max(1, math.ceil(math.log2(x)))


def jobs(quick=False):
    J = {}

    def rd(tag, wb, nlr=4, rb=16, rq=4, ni=4):
        J[f"l1_rd_{tag}_wb{wb}"] = dict(top="l1_rd", sources=["rtl/l1/l1_rd.v"], params=dict(WB=wb, NI=ni, NLR=nlr, RQ=rq, RB=rb, AW=15), params_in_top_only=True, storage=dict(regfile=rb * wb * 8), group=["pe1_4"], groups=G_RD, block="read channel",
                                        lanes=nlr, buffer_words=rb, outstanding=rq, link_words=ni, word_bytes=wb, what=f"read channel: {nlr} lanes, reorder store {rb} words, {rq} requests, link {ni} words, {wb}-byte words")

    def wr(tag, wb, nlw=4, wf=16, wq=4, no=4):
        J[f"l1_wr_{tag}_wb{wb}"] = dict(top="l1_wr", sources=["rtl/l1/l1_wr.v"], params=dict(WB=wb, NO=no, NLW=nlw, WQ=wq, WF=wf, AW=15, MASKG=1), params_in_top_only=True, storage=dict(regfile=(wf + nlw) * wb * 8), group=["pe1_4"], groups=G_WR,
                                        block="write channel", lanes=nlw, buffer_words=wf, outstanding=wq, link_words=no, word_bytes=wb, what=f"write channel: {nlw} lanes, receive FIFO {wf} words, {wq} requests, link {no} words, {wb}-byte words")

    def xb(tag, wb, nb=8, tp=1, np_=2, pol=1, lanes=4, rlat=1):
        J[f"l1_xbar_{tag}_wb{wb}"] = dict(top="l1_xbar", sources=XB, params=dict(NB=nb, WB=wb, DEPTH=4, MASKG=1, TP=tp, RLAT=rlat, NP=np_, NLR=lanes, NLW=lanes, TGW=4, POL=pol, BND=16), params_in_top_only=True,
                                          storage=dict(sram=nb * 4 * wb * 8), group=["pe1_4"], groups=G_XB, block="bank interconnect (arbiters, response routing; banks of 4 words)", banks=nb, port_organisation="1R1W" if tp else "1RW", ports=np_,
                                          policy=f"R{pol}", lanes=lanes, word_bytes=wb, what=f"interconnect: {nb} banks ({'1R1W' if tp else '1RW'}, read latency {rlat}) of 4 words of {wb} bytes, {np_} port(s) of {lanes} + {lanes} lanes, policy R{pol}")

    def top(tag, wb, nb=8, tp=1, np_=2, pol=1):
        J[f"l1_top_{tag}_wb{wb}"] = dict(top="l1_top", sources=TOP, params=dict(NB=nb, DEPTH=4, WB=wb, MASKG=1, TP=tp, RLAT=1, NP=np_, NI=4, NO=4, NLR=4, NLW=4, RQ=4, WQ=4, RB=16, WF=16, POL=pol, BND=16), params_in_top_only=True,
                                         storage=dict(sram=nb * 4 * wb * 8, regfile=np_ * (16 + 16 + 4) * wb * 8), group=["pe1_4"], groups=G_TOP, block="L1 subsystem (channels, interconnect; banks of 4 words)", banks=nb,
                                         port_organisation="1R1W" if tp else "1RW", ports=np_, policy=f"R{pol}", lanes=4, buffer_words=16, word_bytes=wb,
                                         what=f"L1 subsystem: {np_} port(s), {nb} banks ({'1R1W' if tp else '1RW'}) of 4 words of {wb} bytes (the bank depth does not enter the logic), centre channel sizes, policy R{pol}")
    for wb in ((8,) if quick else (8, 64)):
        rd("centre", wb); wr("centre", wb)
    xb("centre", 8)
    if not quick:
        for rb in (4, 8, 32):
            rd(f"store{rb}", 64, rb=rb)
        for wf in (4, 8, 32):
            wr(f"fifo{wf}", 64, wf=wf)
        for q in (4, 8, 32, 64):      # the buffer sizes again at 8-byte words (the control logic without the width of the data path)
            rd(f"store{q}", 8, rb=q); wr(f"fifo{q}", 8, wf=q)
        rd("2lanes", 64, nlr=2); rd("8lanes_link8", 64, nlr=8, ni=8); rd("1request", 64, rq=1); rd("8requests", 64, rq=8)
        wr("2lanes", 64, nlw=2); wr("8lanes_link8", 64, nlw=8, no=8); wr("1request", 64, wq=1); wr("8requests", 64, wq=8)
        xb("centre", 64)
        for nb in (2, 4, 16):
            xb(f"{nb}banks", 64, nb=nb)
        xb("1rw", 64, tp=0); xb("1rw_r3", 64, tp=0, pol=3); xb("1port", 64, np_=1); xb("3ports_1rw", 64, np_=3, tp=0); xb("latency2", 64, rlat=2); xb("2lanes", 64, lanes=2)
        top("1port_1r1w", 64, np_=1); top("2ports_1r1w", 64); top("2ports_1rw", 64, tp=0); top("2ports_1rw_r3", 64, tp=0, pol=3); top("2ports_1r1w", 8); top("2ports_4banks_1rw", 64, nb=4, tp=0)
        for pol, n in ((1, "R1"), (3, "R3")):
            for nc in (2, 4, 6):
                J[f"l1_arb_{n}_c{nc}"] = dict(top="l0_rarb", sources=ARB, params=dict(NC=nc, POL=pol, BND=16, PW=2, AGW=8), params_in_top_only=True, group=["pe1_4"], groups=G_ARB, block="bank arbiter (one bank; the PE-1.3 module)", policy=n,
                                              clients=nc, what=f"arbiter of one L1 bank, policy {n}, {nc} channels" + (", bound 16" if pol == 3 else ""))
        base = dict(SR.JOBS["matrix_subsystem_8x8"])
        p13 = dict(base["params"], INGORG=2, L0RX=1, L0RPOL=3, L0RBND=16, DMAO=1, DOISS=0, DONL=4, DORW=16, DOEGQ=0, DONO=4)
        J["matrix_subsystem_8x8_pe1_3_reference"] = dict(base, params=p13, storage=dict(base["storage"], regfile=base["storage"]["regfile"] + 16 * 64), group=["pe1_4"], groups=None, block="integrated subsystem at 8x8", word_bytes=8,
                                                         what="the integrated matrix / L0 subsystem at 8x8 with both DMA directions (the PE-1.3 point), L1 = 0: the reference for the next rows")
        for tag, lp in (("1r1w", dict(L1TP=1)), ("1rw", dict(L1TP=0))):
            J[f"matrix_subsystem_8x8_pe1_4_l1_{tag}"] = dict(base, params=dict(p13, L1=1, L1NB=8, L1DEPTH=4, L1NP=2, **lp),
                                                             storage=dict(sram=base["storage"].get("sram", 0) + 8 * 4 * 64, regfile=base["storage"]["regfile"] + 16 * 64 + 2 * (16 + 16 + 4) * 64), group=["pe1_4"], groups=None,
                                                             block="integrated subsystem at 8x8", word_bytes=8, port_organisation="1R1W" if lp["L1TP"] else "1RW",
                                                             what=f"the same with the L1 memory subsystem (two ports, eight {'1R1W' if lp['L1TP'] else '1RW'} banks of 4 words, centre channel sizes) on the two DMA links: the integrated PE memory subsystem")
    return J


def main():
    quick = "--quick" in sys.argv
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else ""
    out = os.path.join(ROOT, "build", "pe1_4_synth_quick") if quick else OUT
    os.makedirs(out, exist_ok=True)
    J = {k: v for k, v in jobs(quick).items() if k.startswith(only)}
    SR.JOBS.update(J)
    path = os.path.join(out, "pe1_4_synth.json")
    doc = json.load(open(path)) if os.path.exists(path) and not quick else dict(jobs={})
    rows = []
    for n, j in J.items():
        r = doc["jobs"].get(n)
        if not r or "error" in r or "nand2" not in r:
            r = SR.run(n)
            if j.get("groups") and "nand2" in r and r["nand2"] <= PD_MAX:      # the path analysis walks the mapped netlist in Python: done for the netlists it can walk in minutes
                ING.GROUPS, ING.ENDS = j["groups"]
                try:
                    r["port_depths"] = ING.port_depths(j)
                except Exception as e:
                    r["port_depths_error"] = str(e)[:200]
            r.update({k: j[k] for k in ("block", "policy", "lanes", "buffer_words", "outstanding", "link_words", "banks", "ports", "port_organisation", "clients", "word_bytes") if k in j})
            doc["jobs"][n] = r
            json.dump(doc, open(path, "w"), indent=1)
        st = j.get("storage", {})
        pd = r.get("port_depths") or {}
        worst = sorted(((v, a, b) for a, d in pd.items() for b, v in d.items() if v is not None), reverse=True)
        row = dict(job=n, block=j["block"], what=j["what"], word_bytes=j.get("word_bytes", ""), banks=j.get("banks", ""), port_organisation=j.get("port_organisation", ""), ports=j.get("ports", ""), policy=j.get("policy", ""), lanes=j.get("lanes", ""),
                   buffer_words=j.get("buffer_words", ""), outstanding=j.get("outstanding", ""), link_words=j.get("link_words", ""), clients=j.get("clients", ""),
                   payload_bits_register=st.get("regfile", 0), payload_bits_memory=st.get("sram", 0), flip_flops=r.get("ff"), control_and_metadata_flip_flops=r.get("ff_logic"), nand2=r.get("nand2"),
                   ge_high_with_payload_as_flip_flops=r.get("ge_high"), ge_high_without_payload=r.get("ge_high_logic"), ge_low_without_payload=r.get("ge_low_logic"), depth_nand2=r.get("depth_nand2"),
                   depth_register_to_register=(pd.get("registers") or {}).get("registers"),
                   longest_1=f"{worst[0][1]} -> {worst[0][2]}: {worst[0][0]}" if worst else "", longest_2=f"{worst[1][1]} -> {worst[1][2]}: {worst[1][0]}" if len(worst) > 1 else "",
                   longest_3=f"{worst[2][1]} -> {worst[2][2]}: {worst[2][0]}" if len(worst) > 2 else "", runtime_s=r.get("runtime_s"), evidence="SYNTHESIZED (generic gates)" if "ge_high" in r else f"FAILED: {r.get('error')}")
        rows.append(row)
        print(n, {k: row[k] for k in ("payload_bits_register", "control_and_metadata_flip_flops", "ge_high_without_payload", "depth_nand2", "depth_register_to_register", "longest_1")}, flush=True)
    doc.update(tool=subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip(),
               evidence="SYNTHESIZED (generic gates: no cell library, no memory macro, no wires, no timing); port-group depths MEASURED on the mapped netlist")
    json.dump(doc, open(path, "w"), indent=1)
    if not only:
        with open(os.path.join(ROOT, "results", "pe1_4", "synthesis.csv") if not quick else os.path.join(out, "synthesis.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    bad = [r["job"] for r in rows if r["nand2"] is None]
    print(f"synthesis: {len(rows)} jobs, {len(bad)} failed {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
