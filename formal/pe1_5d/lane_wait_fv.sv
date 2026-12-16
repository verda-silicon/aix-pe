// PE-1.5 stage f.3, group lane (docs/86 section 6; AC-70): what CHANNEL-level round robin gives one LANE request. FORMAL ONLY.
// rtl/l1/l1_xbar.v with its banks and its round-robin arbiters (POL = 1), unchanged, and for port 0 the REAL channel (RD = 0: rtl/l1/l1_wr.v; RD = 1:
// rtl/l1/l1_rd.v, its responses the interconnect's). The lanes of every other port, the requests, the stream, the takes, the flush and the reset are free.
// One symbolic lane `fl` of port 0. w: the cycles its present request has waited. Probed (read, not driven): the round-robin pointer of every bank's arbiter.
//   WRITE  k: the lanes of the channel that ask for the same bank and are not younger than `fl` (cyclic order from lw_first, which IS age order: stream word n
//          goes to lane n mod NLW and a lane is loaded only when free). d: the places from the bank's pointer to this channel.
//          ASSERTED (inductive): w + NC (k - 1) + d <= NLW x NC - 1.  So a write lane request waits at most NLW x NC - 1 cycles.
//   READ   lane j reads the words j, j + NLR, ...: with NLR dividing NB two lanes of one channel NEVER ask for the same bank (asserted), so
//          ASSERTED (inductive): w + d <= NC - 1.  A read lane request waits at most NC - 1 cycles: the channel bound.
// NC: the clients of the bank's arbiter (NP per direction with 1R1W banks, 2 NP with single-port banks). The bank grants in every cycle in which somebody asks
// (it is the real interconnect: nothing is assumed). No assumption on any client.
module lane_wait_fv #(parameter TP = 1, parameter RD = 0, parameter NP = 2, parameter NB = 2, parameter NLR = 2, parameter NLW = 2, parameter RLAT = 1) (input wire clk);
  localparam DEPTH = 2, WB = 1, AW = $clog2(NB * DEPTH), RB = 4, TGW = 2, NI = 2, IW = 2, RQ = 2, WQ = 2, WF = 4, NO = 1, OW = 1, MKW = 1, FPW = 2;
  localparam TR = NP * NLR, TW = NP * NLW, BWD = (NB > 1) ? $clog2(NB) : 1, FWW = (NLW > 1) ? $clog2(NLW) : 1, FRW = (NLR > 1) ? $clog2(NLR) : 1, NCA = 2 * NP;
  localparam NC = (TP != 0) ? NP : 2 * NP, CW = (NC > 1) ? $clog2(NC) : 1, CID = (RD != 0 || TP != 0) ? 0 : NP;      // this channel among the arbiter's clients
  (* anyseq *) reg [TR-1:0] o_rq_valid; (* anyseq *) reg [TR*AW-1:0] o_rq_addr; (* anyseq *) reg [TR*TGW-1:0] o_rq_tag;
  (* anyseq *) reg [TW-1:0] o_wr_valid; (* anyseq *) reg [TW*AW-1:0] o_wr_addr; (* anyseq *) reg [TW*8-1:0] o_wr_data; (* anyseq *) reg [TW-1:0] o_wr_mask; (* anyseq *) reg [NP*FWW-1:0] o_wr_first;
  (* anyseq *) reg rst_any, flush, q_valid; (* anyseq *) reg [31:0] q_addr; (* anyseq *) reg [15:0] q_words; (* anyseq *) reg [7:0] q_id; (* anyseq *) reg [1:0] q_ep; (* anyseq *) reg [OW-1:0] eg_count; (* anyseq *) reg [7:0] eg_data;
  (* anyseq *) reg [IW-1:0] ig_take;
  (* anyconst *) reg [1:0] fl_;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0; wire rst_n = !f_init && !rst_any;
  wire [NB*CW-1:0] p_ptr; (* anyseq *) reg [NB*CW-1:0] pf_p_ptr; \$pos #(.A_SIGNED(0), .A_WIDTH(NB*CW), .Y_WIDTH(NB*CW)) pb_p_ptr (.A(pf_p_ptr), .Y(p_ptr));
  wire [NLW-1:0] lw_valid; wire [NLW*AW-1:0] lw_addr; wire [NLW*8-1:0] lw_data; wire [NLW-1:0] lw_mask; wire [FWW-1:0] lw_first;
  wire [NLR-1:0] lq_valid; wire [NLR*AW-1:0] lq_addr; wire [NLR*TGW-1:0] lq_tag;
  reg [TR-1:0] rq_valid; reg [TR*AW-1:0] rq_addr; reg [TR*TGW-1:0] rq_tag; reg [TW-1:0] wr_valid; reg [TW*AW-1:0] wr_addr; reg [TW*8-1:0] wr_data; reg [TW-1:0] wr_mask; reg [NP*FWW-1:0] wr_first;
  always @* begin
    rq_valid = rst_n ? o_rq_valid : {TR{1'b0}}; rq_addr = o_rq_addr; rq_tag = o_rq_tag; wr_valid = rst_n ? o_wr_valid : {TW{1'b0}}; wr_addr = o_wr_addr; wr_data = o_wr_data; wr_mask = o_wr_mask; wr_first = o_wr_first;
    if (RD != 0) begin rq_valid[0 +: NLR] = lq_valid; rq_addr[0 +: NLR*AW] = lq_addr; rq_tag[0 +: NLR*TGW] = lq_tag; end
    else begin wr_valid[0 +: NLW] = lw_valid; wr_addr[0 +: NLW*AW] = lw_addr; wr_data[0 +: NLW*8] = lw_data; wr_mask[0 +: NLW] = lw_mask; wr_first[0 +: FWW] = lw_first; end
  end
  wire [TR-1:0] rq_grant, rs_valid; wire [TR*TGW-1:0] rs_tag; wire [TR*8-1:0] rs_data; wire [TW-1:0] wr_grant; wire [NB-1:0] b_rd, b_wr; wire [NB*NCA-1:0] b_req, b_gnt;
  l1_xbar #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .MASKG(1), .TP(TP), .RLAT(RLAT), .NP(NP), .NLR(NLR), .NLW(NLW), .TGW(TGW), .POL(1), .BND(4)) dut (.clk(clk), .rst_n(rst_n),
    .rq_valid(rq_valid), .rq_addr(rq_addr), .rq_tag(rq_tag), .rq_grant(rq_grant), .rs_valid(rs_valid), .rs_tag(rs_tag), .rs_data(rs_data),
    .wr_valid(wr_valid), .wr_addr(wr_addr), .wr_data(wr_data), .wr_mask(wr_mask), .wr_first(wr_first), .wr_grant(wr_grant), .cfg_pri({(NCA*2){1'b0}}), .b_rd(b_rd), .b_wr(b_wr), .b_req(b_req), .b_gnt(b_gnt));
  wire q_ready; wire [OW-1:0] eg_take; wire k_valid; wire [7:0] k_id, o_out; wire [1:0] k_ep; wire [IW-1:0] ig_count; wire [NI*8-1:0] ig_data; wire [TGW:0] o_occ, o_infl; wire [FPW:0] o_fifo;
  generate if (RD != 0) begin : g_rd
    l1_rd #(.WB(WB), .NI(NI), .NLR(NLR), .RQ(RQ), .RB(RB), .AW(AW), .FRLAT(RLAT)) u_c (.clk(clk), .rst_n(rst_n), .flush(flush), .cfg_iw(2'd2), .cfg_rmax(8'd255),
      .rq_valid(q_valid), .rq_ready(q_ready), .rq_addr(q_addr), .rq_words(q_words), .rq_last(1'b0), .ig_count(ig_count), .ig_data(ig_data), .ig_take(ig_take),
      .lq_valid(lq_valid), .lq_addr(lq_addr), .lq_tag(lq_tag), .lq_grant(rq_grant[0 +: NLR]), .ls_valid(rs_valid[0 +: NLR]), .ls_tag(rs_tag[0 +: NLR*TGW]), .ls_data(rs_data[0 +: NLR*8]),
      .o_rout(o_out), .o_occ(o_occ), .o_infl(o_infl), .o_wwin(), .o_warb(), .o_wlink(), .st_illegal());
    assign lw_valid = {NLW{1'b0}}; assign lw_addr = {(NLW*AW){1'b0}}; assign lw_first = {FWW{1'b0}};
  end else begin : g_wr
    l1_wr #(.WB(WB), .NO(NO), .NLW(NLW), .WQ(WQ), .WF(WF), .AW(AW), .MASKG(1)) u_c (.clk(clk), .rst_n(rst_n), .flush(flush), .cfg_ew(1'b1), .cfg_wmax(8'd255),
      .wq_valid(q_valid), .wq_ready(q_ready), .wq_addr(q_addr), .wq_words(q_words), .wq_last(1'b0), .wq_id(q_id), .wq_epoch(q_ep), .eg_count(eg_count), .eg_data(eg_data), .eg_take(eg_take),
      .k_valid(k_valid), .k_id(k_id), .k_epoch(k_ep), .lw_valid(lw_valid), .lw_addr(lw_addr), .lw_data(lw_data), .lw_mask(lw_mask), .lw_first(lw_first), .lw_grant(wr_grant[0 +: NLW]),
      .o_wout(o_out), .o_fifo(o_fifo), .es_fifo(), .es_nohdr(), .o_warb(), .st_illegal());
    assign lq_valid = {NLR{1'b0}}; assign lq_addr = {(NLR*AW){1'b0}};
  end endgenerate
  function [BWD-1:0] bk; input [AW-1:0] a; begin bk = (NB > 1) ? a[BWD-1:0] : 1'b0; end endfunction
  // ---- the symbolic lane
  localparam NL = (RD != 0) ? NLR : NLW;
  wire [1:0] fl = fl_;
  wire v = (RD != 0) ? lq_valid[fl] : lw_valid[fl];
  wire [AW-1:0] fa = (RD != 0) ? lq_addr[fl*AW +: AW] : lw_addr[fl*AW +: AW];
  wire g = (RD != 0) ? rq_grant[fl] : wr_grant[fl];
  wire [BWD-1:0] fb = bk(fa);
  wire [CW-1:0] ptr = p_ptr[fb*CW +: CW];
  reg [7:0] w;
  always @(posedge clk or negedge rst_n) if (!rst_n) w <= 8'd0; else w <= (v && !g) ? ((w == 8'hff) ? 8'hff : w + 8'd1) : 8'd0;
  integer j, jj; reg [7:0] k, d, pj, pl;
  always @* begin
    assume (fl < NL);      // (the symbolic lane is a lane)
    if (rst_n) begin
      d = (NC == 1) ? 8'd0 : ((CID + NC - ptr) % NC);
      if (NC > 1) assert (ptr < NC);
      if (RD != 0) begin
        for (j = 0; j < NLR; j = j + 1) for (jj = 0; jj < NLR; jj = jj + 1) if (j < jj && lq_valid[j] && lq_valid[jj]) assert (bk(lq_addr[j*AW +: AW]) != bk(lq_addr[jj*AW +: AW]));   // lanes of one read channel never share a bank
        if (v) assert (w + d <= NC - 1);
        cover (v && w == NC - 1);                                 // the bound is reached
      end else begin
        k = 8'd0; pl = (fl + NLW - lw_first) % NLW;
        for (j = 0; j < NLW; j = j + 1) begin pj = (j + NLW - lw_first) % NLW; if (lw_valid[j] && bk(lw_addr[j*AW +: AW]) == fb && pj <= pl) k = k + 8'd1; end
        if (v) assert (w + NC * (k - 8'd1) + d <= NLW * NC - 1);
        cover (v && w == NC);                                     // a lane waits longer than the channel bound NC - 1: for an older word of its own channel
        cover (v && w == NLW * NC - 1);                           // the lane bound reached (tightness; may be unreachable)
      end
    end
  end
endmodule
