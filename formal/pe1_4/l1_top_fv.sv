// Formal harness of rtl/l1/l1_top.v with one port (PE-1.4, docs/32, requirements F9 to F11). FORMAL ONLY. Bounded checks on a small L1.
// Environment: read and write requests are free (any word address, 0 to MAXW words, any identifier and epoch, in any cycle); the write
// stream offers any number of words with any data; the read stream's consumer takes any number of the offered words; with RESETS = 1 a
// reset comes in any cycle.
//   D1  the link monitor rtl/interfaces/l1_link_monitor.sv on the port (its FORMAL assertions): the obligations E-1 (a) (never more words
//       than owed), C-3, O-3 (a), E-3, T-1, I-1, I-3, C-4, R-1 hold for the whole subsystem                                          (F10, F11)
//   D2  one symbolic word address. The harness follows what the write stream says the word should be (the words taken, in order). A
//       read request accepted while no write request is outstanding, and with no write request accepted until its word for that address
//       has left, returns exactly that word: what an acknowledged write committed is what a later read returns                      (F9)
//       After a reset the word counts as unknown until the stream writes it again: nothing of the time before the reset is relied on  (F11)
module l1_top_fv #(parameter NB = 2, parameter DEPTH = 2, parameter WB = 1, parameter TP = 1, parameter RLAT = 1, parameter NI = 2, parameter NO = 2, parameter NLR = 2, parameter NLW = 2, parameter RQ = 2, parameter WQ = 2,
                   parameter RB = 4, parameter WF = 2, parameter POL = 1, parameter RESETS = 0, parameter MAXW = 3) (input wire clk);
  localparam AW = $clog2(NB * DEPTH), IW = $clog2(NI + 1), OW = $clog2(NO + 1), LBW = $clog2(WB + 1), TGW = (RB > 1) ? $clog2(RB) : 1, FPW = (WF > 1) ? $clog2(WF) : 1, MKW = WB, QW = (RQ > 1) ? $clog2(RQ) : 1, VW = (WQ > 1) ? $clog2(WQ) : 1,
             SH = $clog2(WB), FWW = (NLW > 1) ? $clog2(NLW) : 1;
  (* anyseq *) reg rst_any; (* anyseq *) reg rq_valid; (* anyseq *) reg [AW-1:0] rq_wa; (* anyseq *) reg [15:0] rq_words; (* anyseq *) reg [IW-1:0] take_a;
  (* anyseq *) reg wq_valid; (* anyseq *) reg [AW-1:0] wq_wa; (* anyseq *) reg [15:0] wq_words; (* anyseq *) reg [7:0] wq_id; (* anyseq *) reg [1:0] wq_epoch; (* anyseq *) reg [OW-1:0] eg_count; (* anyseq *) reg [NO*WB*8-1:0] eg_data;
  (* anyconst *) reg [IW-1:0] cfg_iw; (* anyconst *) reg [OW-1:0] cfg_ew; (* anyconst *) reg [7:0] cfg_rmax; (* anyconst *) reg [7:0] cfg_wmax; (* anyconst *) reg [3:0] cfg_pri; (* anyconst *) reg [AW-1:0] fa;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init && !(RESETS != 0 && rst_any);
  wire rq_ready, wq_ready, k_valid, st_illegal; wire [IW-1:0] ig_count; wire [NI*WB*8-1:0] ig_data; wire [OW-1:0] eg_take; wire [7:0] k_id, o_rout, o_wout; wire [1:0] k_epoch;
  wire [TGW:0] o_rocc, o_rinfl; wire [FPW:0] o_wfifo; wire o_rwwin, o_rwarb, o_rwlink, o_wwarb, es_fifo, es_nohdr; wire [NLR-1:0] ob_rvalid, ob_rgrant; wire [NLW-1:0] ob_wvalid, ob_wgrant; wire [NLW*AW-1:0] ob_waddr; wire [NLW*MKW-1:0] ob_wmask;
  wire [NB-1:0] b_rd, b_wr; wire [NB*2-1:0] b_req, b_gnt;
  always @* begin assume (take_a <= ig_count); assume (eg_count <= NO); assume (rq_words <= MAXW); assume (wq_words <= MAXW); assume (rq_wa + rq_words <= NB * DEPTH); assume (wq_wa + wq_words <= NB * DEPTH); end
  l1_top #(.NB(NB), .DEPTH(DEPTH), .WB(WB), .MASKG(1), .TP(TP), .RLAT(RLAT), .NP(1), .NI(NI), .NO(NO), .NLR(NLR), .NLW(NLW), .RQ(RQ), .WQ(WQ), .RB(RB), .WF(WF), .POL(POL), .BND(4)) dut (.clk(clk), .rst_n(rst_n),
    .cfg_iw(cfg_iw), .cfg_ew(cfg_ew), .cfg_rmax(cfg_rmax), .cfg_wmax(cfg_wmax), .cfg_pri(cfg_pri), .rq_valid(rq_valid), .rq_ready(rq_ready), .rq_addr({{(32-AW-SH){1'b0}}, rq_wa} << SH), .rq_words(rq_words), .rq_last({LBW{1'b0}}),
    .ig_count(ig_count), .ig_data(ig_data), .ig_take(take_a), .wq_valid(wq_valid), .wq_ready(wq_ready), .wq_addr({{(32-AW-SH){1'b0}}, wq_wa} << SH), .wq_words(wq_words), .wq_last({LBW{1'b0}}), .wq_id(wq_id), .wq_epoch(wq_epoch),
    .eg_count(eg_count), .eg_data(eg_data), .eg_take(eg_take), .k_valid(k_valid), .k_id(k_id), .k_epoch(k_epoch), .st_illegal(st_illegal), .o_rout(o_rout), .o_wout(o_wout), .o_rocc(o_rocc), .o_rinfl(o_rinfl), .o_wfifo(o_wfifo),
    .o_rwwin(o_rwwin), .o_rwarb(o_rwarb), .o_rwlink(o_rwlink), .o_wwarb(o_wwarb), .es_fifo(es_fifo), .es_nohdr(es_nohdr), .ob_rvalid(ob_rvalid), .ob_rgrant(ob_rgrant), .ob_wvalid(ob_wvalid), .ob_wgrant(ob_wgrant), .ob_waddr(ob_waddr),
    .ob_wmask(ob_wmask), .b_rd(b_rd), .b_wr(b_wr), .b_req(b_req), .b_gnt(b_gnt));
  // ---- D1
  wire [16*8-1:0] mv; wire [31:0] m0, m1, m2;
  l1_link_monitor #(.NI(NI), .NO(NO), .QD(((RQ > WQ) ? RQ : WQ) + 1)) mon (.clk(clk), .rst_n(rst_n), .rq_valid(rq_valid), .rq_ready(rq_ready), .rq_words(rq_words), .ig_count(ig_count), .ig_take(take_a), .wq_valid(wq_valid), .wq_ready(wq_ready),
    .wq_words(wq_words), .wq_id(wq_id), .wq_epoch(wq_epoch), .eg_count(eg_count), .eg_take(eg_take), .k_valid(k_valid), .k_id(k_id), .k_epoch(k_epoch), .lim_r((cfg_rmax < RQ) ? cfg_rmax : RQ), .lim_w((cfg_wmax < WQ) ? cfg_wmax : WQ),
    .viol(mv), .n_rq(m0), .n_wq(m1), .n_k(m2));
  always @* if (rst_n) begin assert (o_rocc + o_rinfl <= RB); assert (o_wfifo <= WF); end
  // ---- D2: the write stream's view of the symbolic word
  reg [WB*8-1:0] gx; reg gknown;
  reg [WQ*AW-1:0] wa_; reg [WQ*16-1:0] wn_; reg [VW-1:0] wh, wt; reg [VW:0] wc_; reg [15:0] woff;
  function [VW-1:0] nxw; input [VW-1:0] q; begin nxw = (q == WQ - 1) ? {VW{1'b0}} : q + 1'b1; end endfunction
  function [QW-1:0] nxr; input [QW-1:0] q; begin nxr = (q == RQ - 1) ? {QW{1'b0}} : q + 1'b1; end endfunction
  wire wacc = wq_valid && wq_ready && rst_n, racc = rq_valid && rq_ready && rst_n;
  // the read requests owed, oldest first: address, words, whether the word for `fa` is to be checked, and against what
  reg [RQ*AW-1:0] ra_; reg [RQ*16-1:0] rn_; reg [RQ-1:0] rc_; reg [RQ*WB*8-1:0] rx_; reg [QW-1:0] rh, rt; reg [QW:0] rcn; reg [15:0] roff;
  integer x, i; reg [VW-1:0] e; reg [VW:0] n; reg [15:0] o; reg [WB*8-1:0] ng; reg nk; reg [QW-1:0] e2; reg [QW:0] n2; reg [15:0] o2; reg [RQ-1:0] rc2;
  always @(posedge clk) if (!rst_n) begin gknown <= 1'b0; wh <= 0; wt <= 0; wc_ <= 0; woff <= 0; rh <= 0; rt <= 0; rcn <= 0; roff <= 0; rc_ <= 0; end else begin
    ng = gx; nk = gknown; e = wh; n = wc_; o = woff;
    for (x = 0; x < NO; x = x + 1) if (x < eg_take && n != 0) begin
      if (wa_[e*AW +: AW] + o[AW-1:0] == fa) begin ng = eg_data[x*WB*8 +: WB*8]; nk = 1'b1; end
      o = o + 16'd1;
      if (o == wn_[e*16 +: 16]) begin o = 16'd0; e = nxw(e); n = n - 1'b1; end
    end
    if (wacc && wq_words != 16'd0) begin wa_[wt*AW +: AW] <= wq_wa; wn_[wt*16 +: 16] <= wq_words; wt <= nxw(wt); n = n + 1'b1; end
    gx <= ng; gknown <= nk; wh <= e; wc_ <= n; woff <= o;
    e2 = rh; n2 = rcn; o2 = roff; rc2 = wacc ? {RQ{1'b0}} : rc_;      // a write request accepted while a read is owed: that read is not checked
    for (i = 0; i < NI; i = i + 1) if (i < take_a && n2 != 0) begin
      o2 = o2 + 16'd1;
      if (o2 == rn_[e2*16 +: 16]) begin o2 = 16'd0; e2 = nxr(e2); n2 = n2 - 1'b1; end
    end
    if (racc && rq_words != 16'd0) begin
      ra_[rt*AW +: AW] <= rq_wa; rn_[rt*16 +: 16] <= rq_words; rx_[rt*WB*8 +: WB*8] <= gx; rc2[rt] = gknown && (o_wout == 8'd0) && !wacc && (wc_ == 0);
      rt <= nxr(rt); n2 = n2 + 1'b1;
    end
    rh <= e2; rcn <= n2; roff <= o2; rc_ <= rc2;
  end
  initial begin gknown = 1'b0; wh = 0; wt = 0; wc_ = 0; woff = 0; rh = 0; rt = 0; rcn = 0; roff = 0; rc_ = 0; end
  reg [QW-1:0] e3; reg [QW:0] n3; reg [15:0] o3; integer j;
  always @* if (rst_n) begin
    e3 = rh; n3 = rcn; o3 = roff;
    for (j = 0; j < NI; j = j + 1) if (j < ig_count && n3 != 0) begin
      if (rc_[e3] && (ra_[e3*AW +: AW] + o3[AW-1:0] == fa)) assert (ig_data[j*WB*8 +: WB*8] == rx_[e3*WB*8 +: WB*8]);
      o3 = o3 + 16'd1;
      if (o3 == rn_[e3*16 +: 16]) begin o3 = 16'd0; e3 = nxr(e3); n3 = n3 - 1'b1; end
    end
  end
endmodule
