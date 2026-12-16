// PE-1.5 stage f.2, group safety (docs/81 section 6): ALIGNMENT of what the region table counts with what the channels of a port hold. FORMAL ONLY.
// rtl/l1/l1_front.v (CFGV = 1, OWN = 1, registered control) with the table, and for each port its guard, its write channel and its read channel exactly as
// rtl/l1/l1_top.v wires them; the interconnect and the banks are NOT here: the lane grants and the read responses are free (the read channel's own formal block
// assumes of the memory what the interconnect is shown to do). Everything else is free: clients, tokens, control operations, flushes, word taking.
//   JW  the table's outstanding WRITE count of a port equals the write channel's own count of accepted, unacknowledged requests whenever the channel holds
//       any; the channel never holds more than the table counts. (Both change on the same two events: the guard's acceptance and the acknowledgment.)
//   JR  the same for READS, between the table's count, the front's read-end tracker and the read channel's count of requests whose last word is not taken;
//       the tracker holds at most two requests more than the channel (those whose end it is still counting), so never more than RQ + 2 (assumption E-b of the table's proof), and its overflow flag is never set
// With S1 and S2 (the channels' lane-ownership lemmas) and the table's watched-request invariants this closes the composition of properties B1 and B2
// (spec/pe1_5/proof_obligations.yaml).
module align_fv #(parameter NP = 2, parameter RLAT = 1, parameter RCM = 1, parameter JR = 0) (input wire clk);      // JR = 1: the read alignment is asserted too (an ATTEMPT)
  localparam WB = 1, AW = 2, CAPW = 4, NI = 1, NO = 1, NLR = 1, NLW = 1, RQ = 2, WQ = 2, RB = 2, WF = 2, IW = 1, OW = 1, TGW = 1, FPW = 1, MKW = 1, LBW = 1, FWW = 1;
  localparam R = 2, GW = 2, RW = 1, PW = (NP > 1) ? $clog2(NP) : 1, TKW = RW + GW;
  (* anyseq *) reg [NP-1:0] cfg_valid, cfg_manage, fl_req, rq_valid, wq_valid, rc_valid; (* anyseq *) reg [NP*(AW+1)-1:0] cfg_wlo, cfg_whi, rc_lo, rc_hi;
  (* anyseq *) reg [NP*32-1:0] rq_addr, wq_addr; (* anyseq *) reg [NP*16-1:0] rq_words, wq_words; (* anyseq *) reg [NP*TKW-1:0] rq_tok, wq_tok; (* anyseq *) reg [NP*8-1:0] wq_id; (* anyseq *) reg [NP*2-1:0] wq_epoch, rc_op;
  (* anyseq *) reg [NP*IW-1:0] ig_take; (* anyseq *) reg [NP*OW-1:0] eg_count; (* anyseq *) reg [NP*NO*8-1:0] eg_data; (* anyseq *) reg [NP*RW-1:0] rc_ent; (* anyseq *) reg [NP*PW-1:0] rc_wr; (* anyseq *) reg [NP*NP-1:0] rc_rdm; (* anyseq *) reg [NP*GW-1:0] rc_gen;
  (* anyseq *) reg [NP*NLR-1:0] lq_grant_a, ls_valid; (* anyseq *) reg [NP*NLR*TGW-1:0] ls_tag; (* anyseq *) reg [NP*NLR*8-1:0] ls_data; (* anyseq *) reg [NP*NLW-1:0] lw_grant_a;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0; wire rst_n = !f_init;
  wire [NP-1:0] c_rq_ready, c_wq_ready, rc_rvalid, cfg_ok, cfg_err, f_fl_req, f_rq_valid, f_wq_valid, a_rq_err, a_wq_err, g_rq_err, g_wq_err, rq_ready, wq_ready, o_open, fl_done, k_valid, rc_ready, rc_err, st_ovf_;
  wire [NP*(AW+1)-1:0] f_wlo, f_whi, a_wlo, a_whi; wire [NP*4-1:0] a_rq_code, a_wq_code, rc_code; wire [NP*3-1:0] g_rq_code, g_wq_code; wire [NP*IW-1:0] ig_count; wire [NP*NI*8-1:0] ig_data; wire [NP*OW-1:0] eg_take;
  wire [NP*2-1:0] p_epoch, rc_state; wire [NP*GW-1:0] rc_gout; wire [R*2-1:0] o_state; wire [R*GW-1:0] o_gen; wire [RW:0] o_used; wire st_ovf; wire [NP*32-1:0] g_rq_addr, g_wq_addr; wire [NP*16-1:0] g_rq_words, g_wq_words;
  wire [NP*8-1:0] f_wqn, f_rqn, f_en, o_rout, o_wout;
  l1_front #(.NP(NP), .WB(WB), .AW(AW), .CAPW(CAPW), .RQ(RQ), .WQ(WQ), .NI(NI), .CFGV(1), .OWN(1), .R(R), .GW(GW), .PR(0), .RC(RCM), .RB(0)) u_f (.clk(clk), .rst_n(rst_n),
    .g_rq_addr(g_rq_addr), .g_rq_words(g_rq_words), .g_wq_addr(g_wq_addr), .g_wq_words(g_wq_words), .rq_ready(c_rq_ready), .wq_ready(c_wq_ready), .rc_rvalid(rc_rvalid),
    .cfg_valid(cfg_valid), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi), .cfg_manage(cfg_manage), .cfg_ok(cfg_ok), .cfg_err(cfg_err), .fl_req(fl_req), .i_fl_req(f_fl_req), .i_cfg_wlo(f_wlo), .i_cfg_whi(f_whi), .a_wlo(a_wlo), .a_whi(a_whi),
    .rq_valid(rq_valid), .rq_addr(rq_addr), .rq_words(rq_words), .rq_tok(rq_tok), .rq_err(a_rq_err), .rq_code(a_rq_code), .wq_valid(wq_valid), .wq_addr(wq_addr), .wq_words(wq_words), .wq_tok(wq_tok), .wq_err(a_wq_err), .wq_code(a_wq_code),
    .i_rq_valid(f_rq_valid), .i_rq_ready(rq_ready), .i_rq_err(g_rq_err), .i_rq_code(g_rq_code), .i_wq_valid(f_wq_valid), .i_wq_ready(wq_ready), .i_wq_err(g_wq_err), .i_wq_code(g_wq_code),
    .o_open(o_open), .fl_done(fl_done), .k_valid(k_valid), .ig_count(ig_count), .ig_take(ig_take),
    .rc_valid(rc_valid), .rc_ready(rc_ready), .rc_op(rc_op), .rc_ent(rc_ent), .rc_lo(rc_lo), .rc_hi(rc_hi), .rc_wr(rc_wr), .rc_rdm(rc_rdm), .rc_gen(rc_gen), .rc_err(rc_err), .rc_code(rc_code), .rc_state(rc_state), .rc_gout(rc_gout),
    .o_state(o_state), .o_gen(o_gen), .o_used(o_used), .st_ovf(st_ovf), .f_wqn(f_wqn), .f_rqn(f_rqn), .f_en(f_en));
  genvar gp;
  generate for (gp = 0; gp < NP; gp = gp + 1) begin : g_port
    wire c_rq_v, c_rq_r, c_wq_v, c_wq_r, flush; wire [NLR-1:0] lq_valid; wire [NLR*AW-1:0] lq_addr; wire [NLR*TGW-1:0] lq_tag; wire [NLW-1:0] lw_valid; wire [NLW*AW-1:0] lw_addr; wire [NLW*8-1:0] lw_data; wire [NLW*MKW-1:0] lw_mask; wire [FWW-1:0] lw_first;
    wire [TGW:0] o_occ, o_infl; wire [FPW:0] o_fifo; wire [7:0] k_id; wire [1:0] k_epoch;
    l1_guard #(.WB(WB), .AW(AW), .CAPW(CAPW), .MASKG(1), .RLAT(RLAT), .WQ(WQ), .EPW(2)) u_g (.clk(clk), .rst_n(rst_n), .fl_req(f_fl_req[gp]), .fl_done(fl_done[gp]), .p_epoch(p_epoch[gp*2 +: 2]),
      .cfg_wlo(f_wlo[gp*(AW+1) +: AW+1]), .cfg_whi(f_whi[gp*(AW+1) +: AW+1]),
      .rq_valid(f_rq_valid[gp]), .rq_ready(rq_ready[gp]), .rq_err(g_rq_err[gp]), .rq_code(g_rq_code[gp*3 +: 3]), .rq_addr(g_rq_addr[gp*32 +: 32]), .rq_words(g_rq_words[gp*16 +: 16]), .rq_last(1'b0),
      .wq_valid(f_wq_valid[gp]), .wq_ready(wq_ready[gp]), .wq_err(g_wq_err[gp]), .wq_code(g_wq_code[gp*3 +: 3]), .wq_addr(g_wq_addr[gp*32 +: 32]), .wq_words(g_wq_words[gp*16 +: 16]), .wq_last(1'b0),
      .wq_id(wq_id[gp*8 +: 8]), .wq_epoch(wq_epoch[gp*2 +: 2]), .c_rq_valid(c_rq_v), .c_rq_ready(c_rq_r), .c_wq_valid(c_wq_v), .c_wq_ready(c_wq_r), .k_valid(k_valid[gp]), .flush(flush),
      .o_open(o_open[gp]), .o_wlo(), .o_whi(), .st_refused());
    l1_rd #(.WB(WB), .NI(NI), .NLR(NLR), .RQ(RQ), .RB(RB), .AW(AW), .FRLAT(RLAT)) u_rd (.clk(clk), .rst_n(rst_n), .flush(flush), .cfg_iw(1'b1), .cfg_rmax(8'd2),
      .rq_valid(c_rq_v), .rq_ready(c_rq_r), .rq_addr(g_rq_addr[gp*32 +: 32]), .rq_words(g_rq_words[gp*16 +: 16]), .rq_last(1'b0), .ig_count(ig_count[gp*IW +: IW]), .ig_data(ig_data[gp*NI*8 +: NI*8]), .ig_take(ig_take[gp*IW +: IW]),
      .lq_valid(lq_valid), .lq_addr(lq_addr), .lq_tag(lq_tag), .lq_grant(lq_grant_a[gp*NLR +: NLR] & lq_valid), .ls_valid(ls_valid[gp*NLR +: NLR]), .ls_tag(ls_tag[gp*NLR*TGW +: NLR*TGW]), .ls_data(ls_data[gp*NLR*8 +: NLR*8]),
      .o_rout(o_rout[gp*8 +: 8]), .o_occ(o_occ), .o_infl(o_infl), .o_wwin(), .o_warb(), .o_wlink(), .st_illegal());
    l1_wr #(.WB(WB), .NO(NO), .NLW(NLW), .WQ(WQ), .WF(WF), .AW(AW), .MASKG(1)) u_wr (.clk(clk), .rst_n(rst_n), .flush(flush), .cfg_ew(1'b1), .cfg_wmax(8'd2),
      .wq_valid(c_wq_v), .wq_ready(c_wq_r), .wq_addr(g_wq_addr[gp*32 +: 32]), .wq_words(g_wq_words[gp*16 +: 16]), .wq_last(1'b0), .wq_id(wq_id[gp*8 +: 8]), .wq_epoch(wq_epoch[gp*2 +: 2]),
      .eg_count(eg_count[gp*OW +: OW]), .eg_data(eg_data[gp*NO*8 +: NO*8]), .eg_take(eg_take[gp*OW +: OW]), .k_valid(k_valid[gp]), .k_id(k_id), .k_epoch(k_epoch),
      .lw_valid(lw_valid), .lw_addr(lw_addr), .lw_data(lw_data), .lw_mask(lw_mask), .lw_first(lw_first), .lw_grant(lw_grant_a[gp*NLW +: NLW] & lw_valid), .o_wout(o_wout[gp*8 +: 8]), .o_fifo(o_fifo), .es_fifo(), .es_nohdr(), .o_warb(), .st_illegal());
    always @* if (rst_n) begin
      // JW
      assert (o_wout[gp*8 +: 8] <= f_wqn[gp*8 +: 8]);
      assert (o_wout[gp*8 +: 8] == 8'd0 || o_wout[gp*8 +: 8] == f_wqn[gp*8 +: 8]);
      if (o_open[gp]) assert (o_wout[gp*8 +: 8] == f_wqn[gp*8 +: 8]);
      // JR
      assert (f_rqn[gp*8 +: 8] == f_en[gp*8 +: 8]);
      if (JR != 0) begin
      assert (o_rout[gp*8 +: 8] <= f_en[gp*8 +: 8]);
      if (o_open[gp]) assert (f_en[gp*8 +: 8] <= o_rout[gp*8 +: 8] + 8'd2);      // the tracker ends a request up to two cycles after the channel does
      assert (f_en[gp*8 +: 8] <= RQ + 2);
      assert (!st_ovf);
      end
      cover (o_wout[gp*8 +: 8] == 8'd2 && o_rout[gp*8 +: 8] == 8'd2); cover (f_wqn[gp*8 +: 8] != 8'd0 && !o_open[gp]); cover (f_en[gp*8 +: 8] != 8'd0 && !o_open[gp]);
    end
  end endgenerate
endmodule
