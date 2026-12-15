"""The checks of PE-1.5a (docs/52 section 2). Read by formal/pe1_5a.py, which supplies C (add a check), H (a harness file), R (a repository file) and the file lists."""


def xb_probes(NB, DEPTH, TR, RLAT, pre="dut", TGW=2, BWD=1):
    """probe wires of xbar_pipe_ind / l1_rt_ind for the banks and the lane pipelines of l1_xbar"""
    p = []
    for b in range(NB):
        for r in range(DEPTH):
            p.append((f"p_mem[{(b*DEPTH + r + 1)*8 - 1}:{(b*DEPTH + r)*8}]", f"{pre}.g_bank[{b}].u.mem[{r}]"))
        p.append((f"p_q1[{(b+1)*8 - 1}:{b*8}]", f"{pre}.g_bank[{b}].u.q1"))
        p.append((f"p_q2[{(b+1)*8 - 1}:{b*8}]", f"{pre}.g_bank[{b}].u.q2"))
    for x in range(TR):
        p.append((f"p_v[{(x+1)*RLAT - 1}:{x*RLAT}]", f"{pre}.g_lane[{x}].v"))
        p.append((f"p_t[{(x+1)*RLAT*TGW - 1}:{x*RLAT*TGW}]", f"{pre}.g_lane[{x}].t"))
        p.append((f"p_k[{(x+1)*RLAT*BWD - 1}:{x*RLAT*BWD}]", f"{pre}.g_lane[{x}].k"))
    return p


# ---------------------------------------------------------------- FA10: the address map (AC-49)
for nb in (1, 2, 4, 8, 16):
    for depth in (2, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768):
        for tp, rlat in ((0, 2), (1, 1)):
            C(f"amap_nb{nb}_d{depth}_tp{tp}_l{rlat}", "FA10", "amap", "amap_fv", [H("amap_fv.sv"), H("l1_bank_addr_stub.sv")] + XB, dict(NB=nb, DEPTH=depth, TP=tp, RLAT=rlat), 6, 3,
              f"INDUCTIVE (k = 3; the property spans the read latency only). Address map of rtl/l1/l1_xbar.v, WORD-addressed, {nb} bank(s) of {depth} words, {'1R1W' if tp else '1RW'}, read latency {rlat}: "
              "M1 the map (w mod NB, w div NB) is injective and in range; M2, M3 the write and the read decode of the RTL are that map, and a response is taken from the bank that was read", cover=6)

# ---------------------------------------------------------------- FA7: the response pipeline of the interconnect and the banks (AC-48)
for tag, par, k in (("1rw_latency_2", dict(TP=0, RLAT=2), 1), ("1r1w_latency_2", dict(TP=1, RLAT=2), 1), ("1rw_latency_1", dict(TP=0, RLAT=1), 1), ("1r1w_latency_1", dict(TP=1, RLAT=1), 1),
                    ("1rw_latency_2_two_ports", dict(TP=0, RLAT=2, NP=2), 1)):
    C(f"pipe_{tag}", "FA7", "pipe", "xbar_pipe_ind", [H("xbar_pipe_ind.sv"), BANK] + XB, par, 10, k,
      "INDUCTIVE. rtl/l1/l1_xbar.v with rtl/l1/l1_bank.v (unchanged; their registers probed), two banks of two one-byte words, two read and two write lanes per port, every lane request free: "
      "P1 the bank word at a symbolic address is its write history; P2 the lane pipelines hold the grants of the last RLAT cycles; P3 a read granted for the word is in its bank's output registers with the word as "
      "it was at the grant; P4 the response comes RLAT cycles after the grant, on its lane, with its tag and that word; P5 a single-port bank makes one access. " + tag,
      probes=xb_probes(2, 2, 2 * par.get("NP", 1), par["RLAT"]), cover=10)


def rt_probes(RLAT, NB=2, DEPTH=2, NLR=2, RQ=2, RB=4, AW=2, TGW=2, NLW=2):
    rd, g = "dut.g_port[0].g_rd_ref.u_rd.", "dut.g_port[0].g_guard.u_g."
    p = [("p_hs", rd + "hs"), ("p_cs", rd + "c_s"), ("p_cv", rd + "c_valid"), ("p_cdone", rd + "c_done"), ("p_cbase", rd + "c_base"), ("p_cwords", rd + "c_words"),
         ("p_qh", rd + "qh"), ("p_qt", rd + "qt"), ("p_qc", rd + "qc"), ("p_rc", rd + "rc"), ("p_sv", rd + "sv"), ("p_sr", rd + "sr"), ("p_sl", rd + "sl"),
         ("p_gst", g + "st"), ("p_gdr", g + "dr"), ("p_lqa", "dut.lq_addr"), ("p_lqt", "dut.lq_tag"), ("p_lwd", "dut.lw_data")]
    p += [(f"p_lw[{(x+1)*17 - 1}:{x*17}]", rd + f"l_w[{x}]") for x in range(NLR)]
    p += [(f"p_qa[{(x+1)*AW - 1}:{x*AW}]", rd + f"qa[{x}]") for x in range(RQ)] + [(f"p_qn[{(x+1)*16 - 1}:{x*16}]", rd + f"qn[{x}]") for x in range(RQ)]
    p += [(f"p_sd[{(x+1)*8 - 1}:{x*8}]", rd + f"sd[{x}]") for x in range(RB)]
    return p + xb_probes(NB, DEPTH, NLR, RLAT, pre="dut.u_x", TGW=TGW)


# ---------------------------------------------------------------- FA8: the read half of the round trip, composed L1, from the invariant (AC-48)
RT = "INDUCTIVE. rtl/l1/l1_top.v under port contract version 2 (guard, both channels, interconnect, banks; unchanged, registers probed), two banks of two one-byte words, one port, every request, the flush and the "
RT += "window free: R1 the stream offers a watched word of an accepted read of a symbolic address only after its bank read was granted and its response stored; R2 that bank read is a read of the address; R3 the word offered "
RT += "is the bank word as it was at that read (the history of the granted writes). With the invariant B, F, C, A, W of formal/pe1_5a/l1_rt_ind.sv; nothing assumed of the L1. "
for tag, par in (("1rw_latency_2", dict(TP=0, RLAT=2)), ("1rw_latency_2_resets", dict(TP=0, RLAT=2, RESETS=1)), ("1r1w_latency_1", dict(TP=1, RLAT=1)), ("1r1w_latency_2", dict(TP=1, RLAT=2)), ("1rw_latency_1", dict(TP=0, RLAT=1))):
    C(f"rt_read_{tag}", "FA8", "rt", "l1_rt_ind", [H("l1_rt_ind.sv")] + L1, par, 12, 1, RT + tag, probes=rt_probes(par["RLAT"]))
# non-vacuity of the delivery: the watched word offered with a known content (a write of the address, then the read), from reset. A cover run of its own, so that its
# cost is not hidden in the proof and a timeout of it is reported as a timeout of the COVER, not of the proof
for tag, par, cd in (("1rw_latency_2", dict(TP=0, RLAT=2), 16), ("1r1w_latency_1", dict(TP=1, RLAT=1), 14)):
    C(f"rt_read_{tag}_reach", "FA8", "rtcov", "l1_rt_ind", [H("l1_rt_ind.sv")] + L1, par, 4, 0,
      f"COVERS within {cd} cycles from reset on the harness of rt_read_{tag}: the watched word waiting; stored; offered; offered with a known content (the checked delivery after a write of the address); a flush that finds it in flight",
      probes=rt_probes(par["RLAT"]), cover=cd, cover_only=True)

# ---------------------------------------------------------------- FA12: an aging-based arbitration decision is reachable (AC-50)
for tag, par, k, cd in (("bound_4", dict(NC=4, BND=4, AGW=4, FBND=7), 10, 24), ("bound_16", dict(NC=4, BND=16, AGW=8, FBND=19), 22, 44)):
    C(f"aging_r3_{tag}", "FA12", "cover", "rarb_aging_cov", [H("rarb_aging_cov.sv")] + ARB, par, cd, k,
      f"INDUCTIVE with COVERS. rtl/memory/l0_rarb.v, policy R3, four channels, {tag}, with the module's own formal block (assumptions, safety, the waiting bound) as in arb_wait_4_R3_{tag}: "
      "covered: a grant against the level order; such a grant to a channel that has asked for at least BND cycles. Asserted in addition: a grant against the level order "
      "goes only to a channel that has reached the age bound", rtl_defines=["FORMAL_RARB"], cover=cd)
C("aging_r3_bound_4_tightness", "FA12", "cover", "rarb_aging_cov", [H("rarb_aging_cov.sv")] + ARB, dict(NC=4, BND=4, AGW=4, FBND=7, TIGHT=1), 30, 0,
  "INFORMATIVE (covers; not a pass criterion). R3 with bound 4, four channels: which waits of exactly BND, BND + 1, BND + 2, BND + 3 cycles before a grant are reachable within 30 cycles: how close a wait comes to the proved bound "
  "BND + NC - 1 = 7", rtl_defines=["FORMAL_RARB"], cover=30, informative=True)

# ---------------------------------------------------------------- FA13: exhaustion of the L1 read reservation window, and its release (AC-50)
# The harnesses of rd_invariant and rd_stream (formal/pe1_4, unchanged files) with cover statements appended in a temporary copy; the assertions of the
# harness and of rtl/l1/l1_rd.v are checked again in the same model, so the covers show that they are not vacuous.
FA13 = '''  // ---- PE-1.5a, FA13 (appended by formal/pe1_5a.py in a temporary copy): the reservation window exhausted, then released
  //   exhausted: a lane holds a word of the request it may not ask for, because every place of the reorder store is in use (stored or reserved)
  //   released:  after that the consumer takes a word, and then a lane is granted a read again
  reg f13_ex, f13_tk, f13_gr; initial begin f13_ex = 1'b0; f13_tk = 1'b0; f13_gr = 1'b0; end
  always @(posedge clk) if (!rst_n) begin f13_ex <= 1'b0; f13_tk <= 1'b0; f13_gr <= 1'b0; end else begin
    if (o_wwin && ({1'b0, o_occ} + {1'b0, o_infl} == RB)) f13_ex <= 1'b1;
    if (f13_ex && take_a != 0) f13_tk <= 1'b1;
    if (f13_tk && |(g_a & lq_valid)) f13_gr <= 1'b1;
  end
  always @* if (rst_n) begin
    cover (o_wwin && ({1'b0, o_occ} + {1'b0, o_infl} == RB));      // the window is exhausted
    cover (o_wwin && o_infl == 0 && o_occ == RB);                   // ... with every place holding a word that the consumer has not taken
    cover (f13_tk);                                                 // a take after the exhaustion
    cover (f13_gr);                                                 // ... and the release: a read is granted again
    cover (f13_gr && ig_count != 0);
  end
endmodule'''
C("rdwin_invariant", "FA13", "cover", "l1_rd_ind", [R("formal", "pe1_4", "l1_rd_ind.sv"), R("rtl", "l1", "l1_rd.v")], dict(), 14, 1,
  "INDUCTIVE with COVERS. The model of rd_invariant (rtl/l1/l1_rd.v with its reservation invariant, every input free), read latency 1: covered within 14 cycles: the reservation window exhausted (a lane may not ask "
  "because every place of the store is in use); the same with every place holding an untaken word; a take after it; a read granted again (the release)", rtl_defines=["FORMAL_L1"], cover=14,
  variant=[("l1_rd_ind.sv", "endmodule", FA13)])
C("rdwin_invariant_latency_2", "FA13", "cover", "l1_rd_ind", [R("formal", "pe1_4", "l1_rd_ind.sv"), R("rtl", "l1", "l1_rd.v")], dict(FRLAT=2), 16, 1,
  "INDUCTIVE with COVERS. The same with read latency 2", rtl_defines=["FORMAL_L1"], cover=16, variant=[("l1_rd_ind.sv", "endmodule", FA13)])
C("rdwin_stream", "FA13", "cover", "l1_rd_fv", [R("formal", "pe1_4", "l1_rd_fv.sv"), R("rtl", "l1", "l1_rd.v")], dict(AW=2, MAXW=5), 12, 0,
  "BOUNDED with COVERS. The model of rd_stream (the reference model of the read stream over a symbolic memory), requests of up to 5 words on a store of 4: the same covers within 14 cycles; the stream assertions hold to "
  "depth 12 in the same model", cover=14, variant=[("l1_rd_fv.sv", "endmodule", FA13)], rtl_defines=["FORMAL_L1"])

# ---------------------------------------------------------------- FA5, FA6: the composed DMA-OUT path, bounded (AC-46, AC-47)
DMAO = [R("rtl", "dma", f) for f in ("l0_dma_out.v", "l0_dma_out_guard.v", "dma_link.v", "l0_ingress_lanes.v")]


def path_probes(NB=2, DEPTH=2):
    return [("p_lwd", "u_l1.lw_data")] + [(f"p_mem[{(b*DEPTH + r + 1)*8 - 1}:{(b*DEPTH + r)*8}]", f"u_l1.u_x.g_bank[{b}].u.mem[{r}]") for b in range(NB) for r in range(DEPTH)]


PATH = ("BOUNDED. The composed DMA-OUT path: L0 read capture (a symbolic constant L0 memory), rtl/dma/l0_dma_out.v behind rtl/dma/l0_dma_out_guard.v, rtl/dma/dma_link.v, rtl/l1/l1_top.v under port contract version 2, "
        "wired as in the subsystem top; descriptors free and not necessarily legal; one symbolic L1 word address: X1 to X3 (each block's assumption of its neighbour asserted at the boundary), D1 (every bank write to the "
        "address is the L0 word of the oldest descriptor that covers it, full mask, stream order, no duplicate, no foreign write), D2 (no completion before that write; the bank word is that L0 word), D3 (completion only "
        "with the L1's acknowledgment), D4 (source release not after completion), D5 (isolation after an abort or a reset). ")
C("path_1r1w", "FA5", "path", "dmao_path_fv", [H("dmao_path_fv.sv")] + DMAO + L1, dict(), 16, 0, PATH + "1R1W banks, read latency 1; ASSUMED: the window's upper limit is inside the capacity", probes=path_probes(), cover=16)
C("path_1rw_latency_2", "FA5", "path", "dmao_path_fv", [H("dmao_path_fv.sv")] + DMAO + L1, dict(TP=0, RLAT=2), 16, 0, PATH + "single-port banks, read latency 2; the same assumption", probes=path_probes(), cover=17)
C("path_resets", "FA5", "path", "dmao_path_fv", [H("dmao_path_fv.sv")] + DMAO + L1, dict(RESETS=1), 14, 0, PATH + "With a reset of the PE side and, independently, of the L1 in any cycle (reset and flush isolation)", probes=path_probes(), cover=16)
C("path_window_beyond_capacity", "FA6", "path", "dmao_path_fv", [H("dmao_path_fv.sv")] + DMAO + L1, dict(WINCAP=0), 14, 0,
  "The same WITHOUT the assumption on the window: is X2 (the L1 never refuses a write request that the transaction guard passed) a property of the RTL, or does it need the window to lie inside the capacity?", probes=path_probes(), expect="FAIL")


def rt2_probes(RLAT, WQ=2, WF=2, NLW=2, AW=2):
    wr = "dut.g_port[0].g_wr_ref.u_wr."
    p = [("p_wqh", wr + "qh"), ("p_wqt", wr + "qt"), ("p_wde", wr + "de"), ("p_wwc", wr + "wc"), ("p_wdn", wr + "dn"), ("p_wdoff", wr + "d_off"), ("p_wexw", wr + "exw"), ("p_wfh", wr + "fh"), ("p_wft", wr + "ft"),
         ("p_wfc", wr + "fc"), ("p_wlv", wr + "l_v"), ("p_wdl", wr + "dl")]
    for nm, reg, w, n in (("p_wqa", "qa", AW, WQ), ("p_wqn", "qn", 16, WQ), ("p_wql", "ql", 1, WQ), ("p_wqrem", "q_rem", 17, WQ), ("p_wfd", "fd", 8, WF), ("p_wla", "l_a", AW, NLW), ("p_wld", "l_d", 8, NLW),
                          ("p_wlm", "l_m", 1, NLW), ("p_wle", "l_e", 1, NLW)):
        p += [(f"{nm}[{(x+1)*w - 1}:{x*w}]", wr + f"{reg}[{x}]") for x in range(n)]
    return rt_probes(RLAT) + p + [("p_gov", "dut.g_port[0].g_guard.u_g.ov"), ("p_goh", "dut.g_port[0].g_guard.u_g.oh"), ("p_got", "dut.g_port[0].g_guard.u_g.ot")]


# ---------------------------------------------------------------- FA8: the whole round trip (read half, write half and their composition), from the invariant (AC-48)
RT2 = ("INDUCTIVE. rtl/l1/l1_top.v under port contract version 2 (unchanged, registers probed), two banks of two one-byte words, one port, every request, the flush and the window free. THE ROUND TRIP (property D2 of "
       "formal/pe1_4c/l1_top_v2_fv.sv): a read accepted while the write stream has put a word at a symbolic address, no write request is outstanding and none is accepted until the delivery, returns that word. With the "
       "invariant of the read half (B, F, C, A, W) and of the write half (V, M, K, O, J, Q) and their composition X, formal/pe1_5a/l1_rt2_ind.sv; nothing assumed of the L1. ")
for tag, par in (("1rw_latency_2", dict(TP=0, RLAT=2)), ("1rw_latency_2_resets", dict(TP=0, RLAT=2, RESETS=1)), ("1r1w_latency_1", dict(TP=1, RLAT=1)), ("1r1w_latency_2", dict(TP=1, RLAT=2)), ("1rw_latency_1", dict(TP=0, RLAT=1))):
    C(f"rt_full_{tag}", "FA8", "rt2", "l1_rt2_ind", [H("l1_rt2_ind.sv")] + L1, par, 8, 1, RT2 + tag, probes=rt2_probes(par["RLAT"]))


# ---------------------------------------------------------------- seeded bugs of the new obligations (docs/54 section 3.5): each must be REFUTED from reset by the named check
def seeded(name, base, fn, old, new, what, row=None, depth=None, expect="FAIL"):
    b = next(c for c in CHECKS if c["name"] == base)
    kw = {k: b[k] for k in ("probes", "variant", "rtl_defines") if k in b}
    C("bug_" + name, row or b["row"], "bugs", b["top"], b["files"], b["params"], depth or (14 if b["group"] == "rt2" else b["depth"]), b["k"], (f"SEEDED BUG (expect a counterexample from reset), refuted by {base}: {what}" if expect == "FAIL" else f"CHANGE PREDICTED NOT TO BE REFUTED by {base}: {what}"), defines=b["defines"], expect=expect,
      mutate=[(fn, old, new)], **kw)


seeded("amap_read_row", "amap_nb4_d256_tp0_l2", "l1_xbar.v", "if (rg[m]) ra = ra | ((DEPTH > 1) ? rq_addr[m*AW + ((NB > 1) ? BWD : 0) +: DW] : 1'b0);", "if (rg[m]) ra = ra | ((DEPTH > 1) ? rq_addr[m*AW +: DW] : 1'b0);",
       "the read row is taken from the low bits of the word address (the bank bits are not skipped): the decode is no longer the map")
seeded("amap_write_bank", "amap_nb4_d256_tp0_l2", "l1_xbar.v", "assign whit[gx] = wr_valid[gx] && (wr_addr[gx*AW +: BWD] == gb); end else begin : g_1 assign whit[gx] = wr_valid[gx]; end", "assign whit[gx] = wr_valid[gx] && (wr_addr[gx*AW + 1 +: BWD] == gb); end else begin : g_1 assign whit[gx] = wr_valid[gx]; end",
       "the write bank is selected by the wrong address bits")
seeded("pipe_response_bank", "pipe_1rw_latency_2", "l1_xbar.v", "assign rs_data[gx*WB*8 +: WB*8] = bq_all[k[(RLAT-1)*BWD +: BWD]*WB*8 +: WB*8];", "assign rs_data[gx*WB*8 +: WB*8] = bq_all[k[0 +: BWD]*WB*8 +: WB*8];",
       "with read latency 2 the response is taken from the bank of the lane's NEWEST grant instead of the grant that is answered")
seeded("pipe_bank_second_register", "pipe_1rw_latency_2", "l1_bank.v", "    q2 <= q1;", "    if (re) q2 <= q1;", "with read latency 2 the bank's second output register moves only in a cycle with a read: a response is stale unless another read follows")
seeded("pipe_bank_register_enable", "pipe_1rw_latency_2", "l1_bank.v", "    if (re) q1 <= mem[a];", "    q1 <= mem[a];",
       "the bank's first output register follows the address without a read enable. NOT A DEFECT of the response: the register is consumed in the cycle after the read at both latencies (the second register copies it "
       "every cycle), so every assertion of the pipeline still holds, inductively. Written first as a seeded bug; kept as a record that the read enable of the register is not needed for the function", expect="NOT DETECTED")
seeded("rt_store_place", "rt_full_1rw_latency_2", "l1_rd.v", "      sd[tx] <= md; sv[tx] <= 1'b1; sr[tx] <= 1'b0;", "      sd[tx ^ 1'b1] <= md; sv[tx] <= 1'b1; sr[tx] <= 1'b0;", "a response is stored in the neighbouring place of the reorder store (lost / misassociated read data)")
seeded("rt_lane_address", "rt_full_1rw_latency_2", "l1_rd.v", "      lq_addr[j*AW +: AW] = c_base + l_w[j];", "      lq_addr[j*AW +: AW] = c_base + l_w[j] + (j == 1 ? 1'b1 : 1'b0);", "lane 1 of the read channel asks for the following address")
seeded("rt_flush_without_quiescence", "rt_full_1rw_latency_2", "l1_guard.v", "      S_OPEN:   if (fl_req) begin st <= S_FLUSH; dr <= RLAT[1:0] - 2'd1; end", "      S_OPEN:   if (fl_req) st <= S_CLOSED;",
       "the quiescence of the flush removed (the expected counterexample of the closure): a response of a read granted before the flush returns after the port has opened again", depth=16)
seeded("rt_write_order", "rt_full_1rw_latency_2", "l1_xbar.v", "assign wg_all[gb*TW + gp*NLW +: NLW] = !wsel[gp] ? {NLW{1'b0}} : (|wf) ? (wf & (~wf + 1'b1)) : (wh & (~wh + 1'b1));", "assign wg_all[gb*TW + gp*NLW +: NLW] = !wsel[gp] ? {NLW{1'b0}} : (wh & (~wh + 1'b1));",
       "the oldest-lane pointer of the write channel is ignored: two words for one address can reach the bank out of stream order")
seeded("rt_write_data_slot", "rt_full_1rw_latency_2", "l1_wr.v", "l_v[k] <= 1'b1; l_a[k] <= qa[de] + woff; l_d[k] <= fd[fh + pos[FWW-1:0]]; l_e[k] <= de;", "l_v[k] <= 1'b1; l_a[k] <= qa[de] + woff; l_d[k] <= fd[fh]; l_e[k] <= de;",
       "every lane loaded in a cycle takes the word at the head of the receive FIFO (data misassociated with its address)")
seeded("rt_write_address", "rt_full_1rw_latency_2", "l1_wr.v", "l_v[k] <= 1'b1; l_a[k] <= qa[de] + woff; l_d[k] <= fd[fh + pos[FWW-1:0]]; l_e[k] <= de;", "l_v[k] <= 1'b1; l_a[k] <= qa[de] + woff + (k == 1 ? 1'b1 : 1'b0); l_d[k] <= fd[fh + pos[FWW-1:0]]; l_e[k] <= de;",
       "lane 1 of the write channel writes to the following address")
seeded("path_ack_one_word_early", "path_1r1w", "l1_wr.v", "assign k_valid = rst_n && !flush && (wc != 8'd0) && (q_rem[qh] == 17'd0);", "assign k_valid = rst_n && !flush && (wc != 8'd0) && (q_rem[qh] <= 17'd1);",
       "the L1 acknowledges a write request while one word is not yet written (premature acknowledgment, so premature completion)")
seeded("path_completion_without_acknowledgment", "path_1r1w", "l0_dma_out.v", "wire comp = (cc != 0) && k_valid && (k_id == ci[cr]) && (k_epoch == cfg_epoch) && !hd[SW-1];", "wire comp = (cc != 0) && !hd[SW-1];",
       "the engine completes a descriptor when its last word has left on the egress stream, without waiting for the L1's acknowledgment (premature completion)")
seeded("path_completion_any_identifier", "path_1r1w", "l0_dma_out.v", "wire comp = (cc != 0) && k_valid && (k_id == ci[cr]) && (k_epoch == cfg_epoch) && !hd[SW-1];", "wire comp = (cc != 0) && k_valid && (k_epoch == cfg_epoch);",
       "the engine completes its oldest started descriptor on ANY acknowledgment of the port's epoch, without comparing the identifier or testing that its words have left. NOT REFUTED IN THE COMPOSITION, and that is the "
       "content of the composition: the L1 acknowledges only its oldest outstanding request, with its identifier, after its last word is written, so the two tests the change removes can never be decisive here. They defend "
       "against an L1 that does not (PE-1.3's contract check gives the engine arbitrary acknowledgments and refutes this change). Bounded: the depth of the check", expect="NOT DETECTED")
seeded("path_guard_window", "path_1r1w", "l0_dma_out_guard.v", "wire bad = v_zero || v_align || v_last || v_range || v_dup || v_region;", "wire bad = v_zero || v_align || v_last || v_dup || v_region;",
       "the transaction guard does not check the L1 destination against the window: the L1 refuses a request the guard passed (boundary X2)")
seeded("path_engine_address", "path_1r1w", "l0_dma_out.v", "assign h_valid = hv; assign h_addr = ha;", "assign h_valid = hv; assign h_addr = ha ^ 32'd1;", "the engine's L1 write request names the neighbouring destination address")
seeded("path_source_release_late", "path_1r1w", "l0_dma_out.v", "assign sr_valid = done_iss; assign sr_id = aid;", "assign sr_valid = 1'b0; assign sr_id = aid;", "the source is never released (D4: a completion without its source release)")
seeded("aging_ignored", "aging_r3_bound_4", "l0_warb.v", "      if (!found) begin found = 1'b1; bx = c; bl = {1'b0, pri[c*PW +: PW]}; ba = age[c]; bp = (WBND != 0) && (age[c] >= WBND); end", "      if (!found) begin found = 1'b1; bx = c; bl = {1'b0, pri[c*PW +: PW]}; ba = age[c]; bp = 1'b0; end",
       "the first candidate's age is ignored (a broken aging rule): the waiting bound fails")
seeded("rdwin_window_one_too_wide", "rdwin_invariant", "l1_rd.v", "      l_win[j] = (l_d < RB);", "      l_win[j] = (l_d <= RB);", "the reservation window is one place too wide: a read is issued without a free place")


# ---------------------------------------------------------------- FA11: simultaneous DMA-IN and DMA-OUT in one formal model (AC-50)
BOTH = ("BOUNDED with COVERS. The composed DMA-OUT path of path_1r1w with all its assertions, plus rtl/dma/l0_dma_in.v on the read side of the same L1 port and under the same link controller (the ingress buffer left out). "
        "Covered: a DMA-IN commit to the L0 in the cycle of a DMA-OUT read grant; an L1 read grant for DMA-IN and an L1 write grant of DMA-OUT in one cycle; a DMA-IN L0 commit and a DMA-OUT L1 commit in one cycle; both "
        "streams moving with descriptors of both directions outstanding; a descriptor of each direction ended OK. ")
C("both_engines_1r1w", "FA11", "both", "both_engines_fv", [H("both_engines_fv.sv"), R("rtl", "dma", "l0_dma_in.v")] + DMAO + L1, dict(), 14, 0, BOTH + "1R1W banks, read latency 1", probes=path_probes(), cover=16)
C("both_engines_1rw", "FA11", "both", "both_engines_fv", [H("both_engines_fv.sv"), R("rtl", "dma", "l0_dma_in.v")] + DMAO + L1, dict(TP=0), 14, 0, BOTH + "Single-port banks: in addition a DMA-OUT write lane waiting for a bank that a DMA-IN read has", probes=path_probes(), cover=17)
C("both_engines_resets", "FA11", "both", "both_engines_fv", [H("both_engines_fv.sv"), R("rtl", "dma", "l0_dma_in.v")] + DMAO + L1, dict(RESETS=1), 12, 0, BOTH + "With resets of both sides: in addition one abort that ends descriptors of both directions", probes=path_probes(), cover=16)

# ---------------------------------------------------------------- FA9: the round trip from reset to depth 16, as a CROSS-CHECK only (docs/54 section 3.3)
TOP2 = [R("formal", "pe1_4c", "l1_top_v2_fv.sv")] + L1 + [R("rtl", "interfaces", "l1_link_monitor.sv")]
C("deep_cross_check_reduced", "FA9", "deep", "l1_top_v2_fv", TOP2, dict(TP=0, RLAT=2, RQ=1, WQ=1, MAXW=1), 16, 0,
  "BOUNDED (16 cycles) on a REDUCED configuration, a cross-check only: the harness of top2_roundtrip_1rw_latency_2_deep (formal/pe1_4c/l1_top_v2_fv.sv, unchanged: D1 to D3 from reset) with one outstanding request each way and "
  "requests of one word. The result holds for this configuration only. The unreduced check (two outstanding requests, up to three words) was NOT ESTABLISHED at the closure (TIMEOUT at 3600 s) and is not run again: "
  "the budget rule forbids restarting a timed-out check", rtl_defines=["FORMAL"], cover=16,
  cover_not_in_configuration={"l1_top_v2_fv.sv:58.75-58.108": "the refusal of a duplicate identifier (code 5) needs a write request outstanding while another is offered and taken: with one outstanding request the port is not ready then"})

# non-vacuity of THE CHECKED DELIVERY (the round trip): a write of the address acknowledged, then a read accepted with no write outstanding, delivered. From reset.
C("rt_full_1rw_latency_2_reach", "FA8", "rtcov", "l1_rt2_ind", [H("l1_rt2_ind.sv")] + L1, dict(TP=0, RLAT=2), 4, 0,
  "COVERS within 18 cycles from reset on the harness of rt_full_1rw_latency_2 (single-port banks, read latency 2): among them THE CHECKED DELIVERY: a read accepted while the address has been written, no write request is "
  "outstanding and none is accepted until its word is offered (`rchk`), and that word offered; also a watched write word behind an older word for the same address, and one followed by a newer",
  probes=rt2_probes(2), cover=18, cover_only=True)
C("rt_full_1r1w_latency_1_reach", "FA8", "rtcov", "l1_rt2_ind", [H("l1_rt2_ind.sv")] + L1, dict(TP=1, RLAT=1), 4, 0,
  "COVERS within 16 cycles from reset on the harness of rt_full_1r1w_latency_1", probes=rt2_probes(1), cover=16, cover_only=True)
