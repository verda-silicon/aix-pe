// PE-1.5 stage f.3, group rdown (docs/86 addition 6): formal/pe1_5d/rdown_fv.sv with ONE REAL PORT (REALP: guard, read channel, write channel, and every
// invariant of that harness) and the other port ABSTRACT: the table and the front are those of two ports, but what the abstract port's guard and channels would
// give is FREE, within four assumed statements (P-a, P-b, P-c below), each of which the same harness ASSERTS of the real port (E-a to E-c of the table, JW).
// So: the real port's read-side ownership holds beside ANY other port that keeps those statements; by the two instances (REALP = 0, 1) every port keeps them.
// The mutual dependence is an induction over time: each statement at a cycle is a function of that port's own modules and of the table's state, which depends
// on earlier cycles only. That step is WRITTEN, not a solver result. FORMAL ONLY. Everything else as in rdown_fv.sv:
// PE-1.5 stage f.3, group rdown (docs/86 section 3): READ-SIDE OWNERSHIP at the lanes, the joint invariant of the read channel, the front's read-end tracker
// and the table's watched read. FORMAL ONLY. The harness of stage f.2's JW (formal/pe1_5d/align_fv.sv): rtl/l1/l1_front.v (CFGV = 1, OWN = 1) with the table,
// and per port the guard, the read channel and the write channel exactly as rtl/l1/l1_top.v wires them; the interconnect and the banks are not here (lane
// grants and read responses free; the read channel's block assumes of the memory what the interconnect is shown to do). Free: clients, tokens, control
// operations of every port (ACQUIRE, SEAL, RELEASE), flushes, word taking, and with RESETS = 1 the L1's reset in any cycle.
// In force as ASSERTIONS here (they are assumptions in the modules' own proofs): the table's environment E-a to E-d (FORMAL_OWN_ENV_ASSERT) and the read
// channel's flush statement (FORMAL_RD_FLUSH_ASSERT). Still ASSUMED: the memory's response (read channel) and the guard's two statements about the write channel.
//   TA-TF  the tracker with one ghost number g_out (words accepted minus words taken): ordered list, legal lengths, no wrap of its modular comparison
//   JA     (open) g_out = the channel's own account          JB  the tracker's last entries are the channel's live requests, with equal lengths
//   JC     a last-word flag in the store exactly where a tracked request ends      JD  tracker = channel + ended-not-yet-tracked; tracker <= RQ; no overflow
//   JE     the channel accepts exactly what the table counts
//   W1-W5  the watched read (the table's, T7): its range inside the entry's; its place in the channel; while it is queued or on the lanes the table holds it
//   B2r    a lane that asks while the watched request is on the lanes asks inside its range, and the table holds it
module rdown_abs_fv #(parameter NP = 2, parameter REALP = 0, parameter RLAT = 1, parameter RCM = 1, parameter RESETS = 0, parameter WIDE = 0, parameter NI = WIDE ? 2 : 1, parameter NLR = WIDE ? 2 : 1, parameter RB = WIDE ? 4 : 2,
                  parameter AW = WIDE ? 3 : 2, parameter CAPW = WIDE ? 8 : 4, parameter RQ = 2, parameter LAGCOV = 0) (input wire clk);
  localparam WB = 1, NO = 1, NLW = 1, WQ = 2, WF = 2, IW = $clog2(NI + 1), OW = 1, TGW = $clog2(RB), FPW = 1, MKW = 1, LBW = 1, FWW = 1;
  localparam R = 2, GW = 2, RW = 1, PW = (NP > 1) ? $clog2(NP) : 1, TKW = RW + GW;
  localparam RQF = RQ + 2, FW = $clog2(RQF), SW = 16 + FW + 2, QPW = (RQ > 1) ? $clog2(RQ) : 1;
  (* anyseq *) reg [NP-1:0] cfg_valid, cfg_manage, fl_req, rq_valid, wq_valid, rc_valid; (* anyseq *) reg [NP*(AW+1)-1:0] cfg_wlo, cfg_whi, rc_lo, rc_hi;
  (* anyseq *) reg [NP*32-1:0] rq_addr, wq_addr; (* anyseq *) reg [NP*16-1:0] rq_words, wq_words; (* anyseq *) reg [NP*TKW-1:0] rq_tok, wq_tok; (* anyseq *) reg [NP*8-1:0] wq_id; (* anyseq *) reg [NP*2-1:0] wq_epoch, rc_op;
  (* anyseq *) reg [NP*IW-1:0] ig_take; (* anyseq *) reg [NP*OW-1:0] eg_count; (* anyseq *) reg [NP*NO*8-1:0] eg_data; (* anyseq *) reg [NP*RW-1:0] rc_ent; (* anyseq *) reg [NP*PW-1:0] rc_wr; (* anyseq *) reg [NP*NP-1:0] rc_rdm; (* anyseq *) reg [NP*GW-1:0] rc_gen;
  (* anyseq *) reg [NP*NLR-1:0] lq_grant_a, ls_valid; (* anyseq *) reg [NP*NLR*TGW-1:0] ls_tag; (* anyseq *) reg [NP*NLR*8-1:0] ls_data; (* anyseq *) reg [NP*NLW-1:0] lw_grant_a; (* anyseq *) reg rst_any;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0; wire rst_n = !f_init && !(RESETS != 0 && rst_any);
  wire [NP-1:0] c_rq_ready, c_wq_ready, rc_rvalid, cfg_ok, cfg_err, f_fl_req, f_rq_valid, f_wq_valid, a_rq_err, a_wq_err, g_rq_err, g_wq_err, rq_ready, wq_ready, o_open, fl_done, k_valid, rc_ready, rc_err;
  wire [NP*(AW+1)-1:0] f_wlo, f_whi, a_wlo, a_whi; wire [NP*4-1:0] a_rq_code, a_wq_code, rc_code; wire [NP*3-1:0] g_rq_code, g_wq_code; wire [NP*IW-1:0] ig_count; wire [NP*NI*8-1:0] ig_data; wire [NP*OW-1:0] eg_take;
  wire [NP*2-1:0] p_epoch, rc_state; wire [NP*GW-1:0] rc_gout; wire [R*2-1:0] o_state; wire [R*GW-1:0] o_gen; wire [RW:0] o_used; wire st_ovf; wire [NP*32-1:0] g_rq_addr, g_wq_addr; wire [NP*16-1:0] g_rq_words, g_wq_words;
  wire [NP*8-1:0] f_wqn, f_rqn, f_en, o_rout, o_wout;
  wire [NP*FW-1:0] fj_eh, fj_et; wire [NP*RQF*SW-1:0] fj_ce; wire [NP*SW-1:0] fj_snt, fj_acp; wire [NP-1:0] fj_rend, fj_racc; wire [PW-1:0] fj_fp; wire fj_grv, fj_pick; wire [7:0] fj_grpos; wire [AW:0] fj_grlo, fj_grhi;
  l1_front #(.NP(NP), .WB(WB), .AW(AW), .CAPW(CAPW), .RQ(RQ), .WQ(WQ), .NI(NI), .CFGV(1), .OWN(1), .R(R), .GW(GW), .PR(0), .RC(RCM), .RB(0)) u_f (.clk(clk), .rst_n(rst_n),
    .g_rq_addr(g_rq_addr), .g_rq_words(g_rq_words), .g_wq_addr(g_wq_addr), .g_wq_words(g_wq_words), .rq_ready(c_rq_ready), .wq_ready(c_wq_ready), .rc_rvalid(rc_rvalid),
    .cfg_valid(cfg_valid), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi), .cfg_manage(cfg_manage), .cfg_ok(cfg_ok), .cfg_err(cfg_err), .fl_req(fl_req), .i_fl_req(f_fl_req), .i_cfg_wlo(f_wlo), .i_cfg_whi(f_whi), .a_wlo(a_wlo), .a_whi(a_whi),
    .rq_valid(rq_valid), .rq_addr(rq_addr), .rq_words(rq_words), .rq_tok(rq_tok), .rq_err(a_rq_err), .rq_code(a_rq_code), .wq_valid(wq_valid), .wq_addr(wq_addr), .wq_words(wq_words), .wq_tok(wq_tok), .wq_err(a_wq_err), .wq_code(a_wq_code),
    .i_rq_valid(f_rq_valid), .i_rq_ready(rq_ready), .i_rq_err(g_rq_err), .i_rq_code(g_rq_code), .i_wq_valid(f_wq_valid), .i_wq_ready(wq_ready), .i_wq_err(g_wq_err), .i_wq_code(g_wq_code),
    .o_open(o_open), .fl_done(fl_done), .k_valid(k_valid), .ig_count(ig_count), .ig_take(ig_take),
    .rc_valid(rc_valid), .rc_ready(rc_ready), .rc_op(rc_op), .rc_ent(rc_ent), .rc_lo(rc_lo), .rc_hi(rc_hi), .rc_wr(rc_wr), .rc_rdm(rc_rdm), .rc_gen(rc_gen), .rc_err(rc_err), .rc_code(rc_code), .rc_state(rc_state), .rc_gout(rc_gout),
    .o_state(o_state), .o_gen(o_gen), .o_used(o_used), .st_ovf(st_ovf), .f_wqn(f_wqn), .f_rqn(f_rqn), .f_en(f_en),
    .fj_eh(fj_eh), .fj_et(fj_et), .fj_ce(fj_ce), .fj_snt(fj_snt), .fj_acp(fj_acp), .fj_rend(fj_rend), .fj_racc(fj_racc), .fj_fp(fj_fp), .fj_grv(fj_grv), .fj_pick(fj_pick), .fj_grpos(fj_grpos), .fj_grlo(fj_grlo), .fj_grhi(fj_grhi));
  always @* if (rst_n) assert (!st_ovf);
  // Probed (read, not driven; formal/pe1_5a.py connects them after flattening): per port the guard's state and flush countdown and the read channel's flush
  // monitor. They tie the monitor to the guard, which makes the channel's flush statement (asserted here, FORMAL_RD_FLUSH_ASSERT) inductive at read latency 2
  // to 4: the first recorded run of this harness lacked this link and was NOT ESTABLISHED at latency 2 and 4 (kept: rdown_first_run_no_flush_link.json).
  wire [7:0] p_gs; (* anyseq *) reg [7:0] pf_p_gs; \$pos #(.A_SIGNED(0), .A_WIDTH(8), .Y_WIDTH(8)) pb_p_gs (.A(pf_p_gs), .Y(p_gs));      // (the real port's only)
  genvar gp;
  // the ABSTRACT ports: what their guard and channels give the front and the table is free, within the four statements that the REAL port is shown to satisfy
  (* anyseq *) reg [NP-1:0] a_rq_ready, a_wq_ready, a_open, a_fldone, a_k; (* anyseq *) reg [NP*3-1:0] a_rc, a_wc; (* anyseq *) reg [NP*IW-1:0] a_igc;
  generate for (gp = 0; gp < NP; gp = gp + 1) begin : g_port
   if (gp != REALP) begin : g_a
    assign rq_ready[gp] = a_rq_ready[gp]; assign wq_ready[gp] = a_wq_ready[gp]; assign o_open[gp] = a_open[gp]; assign fl_done[gp] = a_fldone[gp]; assign k_valid[gp] = a_k[gp];
    assign g_rq_code[gp*3 +: 3] = a_rc[gp*3 +: 3]; assign g_wq_code[gp*3 +: 3] = a_wc[gp*3 +: 3]; assign ig_count[gp*IW +: IW] = a_igc[gp*IW +: IW];
    assign g_rq_err[gp] = f_rq_valid[gp] && a_rq_ready[gp] && (a_rc[gp*3 +: 3] != 3'd0); assign g_wq_err[gp] = f_wq_valid[gp] && a_wq_ready[gp] && (a_wc[gp*3 +: 3] != 3'd0);
    assign o_rout[gp*8 +: 8] = 8'd0; assign o_wout[gp*8 +: 8] = 8'd0; assign p_epoch[gp*2 +: 2] = 2'd0;
    always @* if (rst_n) begin
      assume (!(a_fldone[gp] && a_open[gp]));                              // P-c: a flush is done only while the port is not open (the real port: E-c, asserted)
      assume (!a_rq_ready[gp] || a_open[gp]); assume (!a_wq_ready[gp] || a_open[gp]);      // P-a: ready only while open (the real port: E-a, asserted)
      assume (!(fj_racc[gp] && f_rqn[gp*8 +: 8] == RQF));                  // P-b, reads: E-b (the real port: asserted, from the tracker's count <= RQ)
      assume (!(a_wq_ready[gp] && f_wqn[gp*8 +: 8] >= WQ));                // P-b, writes: not ready while the table counts WQ (the real port: JW and the channel's ready)
      assert (f_rqn[gp*8 +: 8] == f_en[gp*8 +: 8]);
    end
   end else begin : g_r
    wire c_rq_v, c_rq_r, c_wq_v, c_wq_r, flush; wire [NLR-1:0] lq_valid; wire [NLR*AW-1:0] lq_addr; wire [NLR*TGW-1:0] lq_tag; wire [NLW-1:0] lw_valid; wire [NLW*AW-1:0] lw_addr; wire [NLW*8-1:0] lw_data; wire [NLW*MKW-1:0] lw_mask; wire [FWW-1:0] lw_first;
    wire [TGW:0] o_occ, o_infl; wire [FPW:0] o_fifo; wire [7:0] k_id; wire [1:0] k_epoch;
    wire [QPW:0] q_c; wire [QPW-1:0] q_h; wire [RQ*16-1:0] q_n; wire [RQ*AW-1:0] q_a; wire c_v, c_li, c_accq; wire [AW-1:0] c_b; wire [15:0] c_w; wire signed [20:0] c_fd; wire [RB-1:0] s_last;
    l1_guard #(.WB(WB), .AW(AW), .CAPW(CAPW), .MASKG(1), .RLAT(RLAT), .WQ(WQ), .EPW(2)) u_g (.clk(clk), .rst_n(rst_n), .fl_req(f_fl_req[gp]), .fl_done(fl_done[gp]), .p_epoch(p_epoch[gp*2 +: 2]),
      .cfg_wlo(f_wlo[gp*(AW+1) +: AW+1]), .cfg_whi(f_whi[gp*(AW+1) +: AW+1]),
      .rq_valid(f_rq_valid[gp]), .rq_ready(rq_ready[gp]), .rq_err(g_rq_err[gp]), .rq_code(g_rq_code[gp*3 +: 3]), .rq_addr(g_rq_addr[gp*32 +: 32]), .rq_words(g_rq_words[gp*16 +: 16]), .rq_last(1'b0),
      .wq_valid(f_wq_valid[gp]), .wq_ready(wq_ready[gp]), .wq_err(g_wq_err[gp]), .wq_code(g_wq_code[gp*3 +: 3]), .wq_addr(g_wq_addr[gp*32 +: 32]), .wq_words(g_wq_words[gp*16 +: 16]), .wq_last(1'b0),
      .wq_id(wq_id[gp*8 +: 8]), .wq_epoch(wq_epoch[gp*2 +: 2]), .c_rq_valid(c_rq_v), .c_rq_ready(c_rq_r), .c_wq_valid(c_wq_v), .c_wq_ready(c_wq_r), .k_valid(k_valid[gp]), .flush(flush),
      .o_open(o_open[gp]), .o_wlo(), .o_whi(), .st_refused());
    l1_rd #(.WB(WB), .NI(NI), .NLR(NLR), .RQ(RQ), .RB(RB), .AW(AW), .FRLAT(RLAT)) u_rd (.clk(clk), .rst_n(rst_n), .flush(flush), .cfg_iw(NI[IW-1:0]), .cfg_rmax(8'd255),
      .rq_valid(c_rq_v), .rq_ready(c_rq_r), .rq_addr(g_rq_addr[gp*32 +: 32]), .rq_words(g_rq_words[gp*16 +: 16]), .rq_last(1'b0), .ig_count(ig_count[gp*IW +: IW]), .ig_data(ig_data[gp*NI*8 +: NI*8]), .ig_take(ig_take[gp*IW +: IW]),
      .lq_valid(lq_valid), .lq_addr(lq_addr), .lq_tag(lq_tag), .lq_grant(lq_grant_a[gp*NLR +: NLR] & lq_valid), .ls_valid(ls_valid[gp*NLR +: NLR]), .ls_tag(ls_tag[gp*NLR*TGW +: NLR*TGW]), .ls_data(ls_data[gp*NLR*8 +: NLR*8]),
      .o_rout(o_rout[gp*8 +: 8]), .o_occ(o_occ), .o_infl(o_infl), .o_wwin(), .o_warb(), .o_wlink(), .st_illegal(),
      .fj_qc(q_c), .fj_qh(q_h), .fj_qn(q_n), .fj_qa(q_a), .fj_cv(c_v), .fj_cb(c_b), .fj_cw(c_w), .fj_fd(c_fd), .fj_last(s_last), .fj_li(c_li), .fj_accq(c_accq));
    l1_wr #(.WB(WB), .NO(NO), .NLW(NLW), .WQ(WQ), .WF(WF), .AW(AW), .MASKG(1)) u_wr (.clk(clk), .rst_n(rst_n), .flush(flush), .cfg_ew(1'b1), .cfg_wmax(8'd2),
      .wq_valid(c_wq_v), .wq_ready(c_wq_r), .wq_addr(g_wq_addr[gp*32 +: 32]), .wq_words(g_wq_words[gp*16 +: 16]), .wq_last(1'b0), .wq_id(wq_id[gp*8 +: 8]), .wq_epoch(wq_epoch[gp*2 +: 2]),
      .eg_count(eg_count[gp*OW +: OW]), .eg_data(eg_data[gp*NO*8 +: NO*8]), .eg_take(eg_take[gp*OW +: OW]), .k_valid(k_valid[gp]), .k_id(k_id), .k_epoch(k_epoch),
      .lw_valid(lw_valid), .lw_addr(lw_addr), .lw_data(lw_data), .lw_mask(lw_mask), .lw_first(lw_first), .lw_grant(lw_grant_a[gp*NLW +: NLW] & lw_valid), .o_wout(o_wout[gp*8 +: 8]), .o_fifo(o_fifo), .es_fifo(), .es_nohdr(), .o_warb(), .st_illegal());
    // ---- ghosts: words accepted minus words taken, as a number; the watched read as the channel sees it
    wire [IW-1:0] tkf = (ig_take[gp*IW +: IW] < ig_count[gp*IW +: IW]) ? ig_take[gp*IW +: IW] : ig_count[gp*IW +: IW];
    wire [7:0] en = f_en[gp*8 +: 8]; wire [FW-1:0] eh = fj_eh[gp*FW +: FW], et = fj_et[gp*FW +: FW]; wire [SW-1:0] snt = fj_snt[gp*SW +: SW], acp = fj_acp[gp*SW +: SW];
    wire racc = fj_racc[gp], rend = fj_rend[gp]; wire [7:0] rc = o_rout[gp*8 +: 8]; wire open = o_open[gp];
    wire mine = (fj_fp == gp);
    reg signed [23:0] g_out; reg h_p; reg [AW:0] h_lo, h_hi; reg [7:0] h_b;
    wire hp = h_p && open;      // (h_p falls one cycle after the port closes)
    always @(posedge clk or negedge rst_n) if (!rst_n) begin g_out <= 24'sd0; h_p <= 1'b0; end else begin
      if (fl_done[gp]) g_out <= 24'sd0; else g_out <= g_out + (racc ? $signed({8'd0, g_rq_words[gp*16 +: 16]}) : 24'sd0) - $signed({{(24-IW){1'b0}}, tkf});
      if (!open) h_p <= 1'b0;
      else if (mine && fj_pick) begin h_p <= 1'b1; h_lo <= g_rq_addr[gp*32 +: AW+1]; h_hi <= g_rq_addr[gp*32 +: AW+1] + g_rq_words[gp*16 +: AW+1]; h_b <= 8'd0; end
      else if (h_p && racc && h_b != 8'hff) h_b <= h_b + 8'd1;      // (saturating: after the watched request has ended the port may stay open for ever)
    end
    integer i, j, ix; reg [RQF*SW-1:0] Ev; reg [RQF*SW-1:0] uv; reg signed [RQF*24-1:0] cv; reg [SW-1:0] u; reg signed [23:0] su, c0, cc, lens, lk; reg [7:0] m, ecnt, idx; reg hit;
    wire [1:0] g_st = p_gs[0 +: 2], g_dr = p_gs[2 +: 2]; wire [2:0] r_flc = p_gs[4 +: 3]; wire r_fr = p_gs[7];
    always @* if (rst_n) begin
      // ---- the guard's flush and the read channel's monitor of it (HELD 0, OPEN 1, FLUSH 2, CLOSED 3)
      if (g_st == 2'd0) assert (r_fr);
      if (g_st == 2'd2) assert (!r_fr && ({1'b0, r_flc} + {2'd0, g_dr} == RLAT - 1));
      if (g_st == 2'd3) assert (r_fr || r_flc >= RLAT);
      // ---- the tracker alone (TA to TF)
      for (i = 0; i < RQF; i = i + 1) begin ix = eh + i; if (ix >= RQF) ix = ix - RQF; Ev[i*SW +: SW] = fj_ce[(gp*RQF + ix)*SW +: SW]; end
      assert (en <= RQF && eh < RQF && et < RQF && ((eh + en) % RQF) == et);                                                     // TA
      su = 24'sd0; uv = {(RQF*SW){1'b0}};
      for (i = 1; i < RQF; i = i + 1) begin
        u = Ev[i*SW +: SW] - Ev[(i-1)*SW +: SW]; uv[i*SW +: SW] = u;
        if (i < en) begin assert (u >= 1 && u <= 65535); su = su + $signed({4'd0, u}); end                                         // TD
      end
      c0 = g_out - su; cc = c0;
      for (i = 0; i < RQF; i = i + 1) begin if (i != 0) cc = cc + $signed({4'd0, uv[i*SW +: SW]}); cv[i*24 +: 24] = cc; end      // cv[i]: end position of the i-th tracked request minus words taken
      assert (g_out[SW-1:0] == acp - snt);                                                                                         // TB
      assert (g_out >= 0);                                                                                                         // TF
      if (en != 0) begin assert (acp == Ev[(en-1)*SW +: SW]); assert (c0 <= 24'sd65535); assert ((Ev[0 +: SW] - snt) == c0[SW-1:0]); end else assert (g_out == 0);   // TC, TE
      assert (rend == (en != 0 && c0 <= 0 && !fl_done[gp]));        // so: the tracker ends its oldest request exactly when that request's last word has been taken
      assert (en <= RQ);                                            // JD: with it E-b of the table (asserted in rtl/l1/l1_own.v here) and no overflow
      assert (f_rqn[gp*8 +: 8] == en);
      assert (c_accq == racc);                                      // JE
      // JW of stage f.2 (the write counts), part of this induction because E-b for writes is asserted here
      assert (o_wout[gp*8 +: 8] <= f_wqn[gp*8 +: 8]); assert (o_wout[gp*8 +: 8] == 8'd0 || o_wout[gp*8 +: 8] == f_wqn[gp*8 +: 8]); if (open) assert (o_wout[gp*8 +: 8] == f_wqn[gp*8 +: 8]);
      m = q_c + c_v;
      if (open) begin
        assert (en >= m);
        lens = c_v ? $signed({8'd0, c_w}) : 24'sd0;
        for (j = 0; j < RQ; j = j + 1) if (j < q_c) lens = lens + $signed({8'd0, q_n[((q_h + j) % RQ)*16 +: 16]});
        assert (g_out == $signed({{3{c_fd[20]}}, c_fd}) + lens);                                                                   // JA
        for (j = 0; j < RQ + 1; j = j + 1) if (j < m) begin                                                                        // JB
          idx = en - m + j;
          lk = (c_v && j == 0) ? $signed({8'd0, c_w}) : $signed({8'd0, q_n[((q_h + j - c_v) % RQ)*16 +: 16]});
          if (idx >= 1) assert ($signed({4'd0, uv[idx*SW +: SW]}) == lk);
        end
        for (j = 0; j < RB; j = j + 1) begin                                                                                       // JC
          hit = 1'b0;
          for (i = 0; i < RQF; i = i + 1) if (i + m < en && $signed(cv[i*24 +: 24]) == j + 1) hit = 1'b1;
          if (c_v && c_li && ($signed({{3{c_fd[20]}}, c_fd}) + $signed({8'd0, c_w}) == j + 1)) hit = 1'b1;
          assert (s_last[j] == hit);
        end
        ecnt = 8'd0; for (i = 0; i < RQF; i = i + 1) if (i < en && $signed(cv[i*24 +: 24]) <= 0) ecnt = ecnt + 8'd1;
        assert (en == rc + ecnt);                                                                                                  // JD
      end
      // ---- the watched read of the table (T7), as the channel holds it
      if (h_p) assert (mine && h_lo < h_hi && h_hi <= CAPW);
      if (hp && h_b < m) assert (fj_grv);                                                                                         // W5: queued or on the lanes -> the table holds it
      if (hp && fj_grv) begin assert (fj_grlo <= h_lo && h_hi <= fj_grhi); assert (fj_grpos < en && en - 8'd1 - fj_grpos == h_b); end   // W1, W2
      if (hp && h_b < q_c) begin ix = (q_h + q_c - 1 - h_b) % RQ; assert (q_a[ix*AW +: AW] == h_lo[AW-1:0] && {1'b0, q_n[ix*16 +: 16]} == h_hi - h_lo); end   // W3
      if (hp && c_v && h_b == q_c) assert (c_b == h_lo[AW-1:0] && {1'b0, c_w} == h_hi - h_lo);                                    // W4
      for (j = 0; j < NLR; j = j + 1) if (hp && lq_valid[j] && h_b == q_c) begin                                                  // B2r
        assert (fj_grv && {1'b0, lq_addr[j*AW +: AW]} >= h_lo && {1'b0, lq_addr[j*AW +: AW]} < h_hi && fj_grlo <= h_lo && h_hi <= fj_grhi);
      end
      cover (hp && lq_valid != {NLR{1'b0}} && h_b == q_c);          // a lane asks for a word of the watched request
      cover (hp && h_b == q_c && c_v && en > m);                    // ... while an older request is still tracked
      cover (hp && !fj_grv);                                        // the watched request has ended in the table, the port still open
      if (NI >= RQ) cover (open && en == RQ && rc == 8'd0);                        // the tracker RQ requests behind the channel
      if (LAGCOV != 0) cover (open && en >= rc + 8'd3);              // lemma JR of stage f.2 ("at most 2 above") was wrong as stated
    end
   end
  end endgenerate
endmodule
