// L1 memory subsystem (PE-1.4, docs/30). EXPERIMENTAL: a parameterized memory server; no parameter value here is a decision.
//
//   NB banks of DEPTH words of WB bytes behind a macro boundary (l1_bank), 1RW or 1R1W (TP), read latency RLAT; capacity NB * DEPTH * WB bytes.
//   NP identical ports. A port is one read channel (l1_rd: read request -> word stream) and one write channel (l1_wr: write request and
//   word stream -> commit -> acknowledgment). The vectors below hold port p at index p. Port 0 is the port the PE's two DMA links use
//   (docs/25); what is behind any other port is not specified here: the module has no parameter, port or constant that names a matrix
//   dimension, a model, an interconnect or a die.
//   Per port and direction: link width (NI, NO; runtime limits cfg_iw, cfg_ew), lanes (NLR, NLW), outstanding requests (RQ, WQ;
//   runtime limits cfg_rmax, cfg_wmax), reorder store (RB words), receive FIFO (WF words). Bank arbitration over the 2 NP channels:
//   POL, BND, levels cfg_pri (client p: read channel of port p; client NP + p: write channel of port p).
//   Ordering between ports is the order of the bank grants; a client that needs more (read after another port's write) waits for
//   that write's acknowledgment.
module l1_top #(parameter NB = 4, parameter DEPTH = 64, parameter WB = 8, parameter MASKG = 1, parameter TP = 1, parameter RLAT = 1, parameter NP = 1,
                parameter NI = 4, parameter NO = 4, parameter NLR = 4, parameter NLW = 4, parameter RQ = 4, parameter WQ = 4, parameter RB = 16, parameter WF = 16,
                parameter POL = 1, parameter BND = 16,
                parameter AW = (NB * DEPTH > 1) ? $clog2(NB * DEPTH) : 1, parameter TGW = (RB > 1) ? $clog2(RB) : 1, parameter IW = $clog2(NI + 1), parameter OW = $clog2(NO + 1),
                parameter LBW = $clog2(WB + 1), parameter MKW = WB / MASKG, parameter FWW = (NLW > 1) ? $clog2(NLW) : 1, parameter FPW = (WF > 1) ? $clog2(WF) : 1,
                parameter SBW = (WB > 1) ? $clog2(WB) : 1) (
  input  wire clk, input wire rst_n,
  input  wire [NP*IW-1:0] cfg_iw, input wire [NP*OW-1:0] cfg_ew, input wire [NP*8-1:0] cfg_rmax, input wire [NP*8-1:0] cfg_wmax, input wire [NP*4-1:0] cfg_pri,
  // read channels
  input  wire [NP-1:0] rq_valid, output wire [NP-1:0] rq_ready, input wire [NP*32-1:0] rq_addr, input wire [NP*16-1:0] rq_words, input wire [NP*LBW-1:0] rq_last,
  output wire [NP*IW-1:0] ig_count, output wire [NP*NI*WB*8-1:0] ig_data, input wire [NP*IW-1:0] ig_take,
  // write channels
  input  wire [NP-1:0] wq_valid, output wire [NP-1:0] wq_ready, input wire [NP*32-1:0] wq_addr, input wire [NP*16-1:0] wq_words, input wire [NP*LBW-1:0] wq_last,
  input  wire [NP*8-1:0] wq_id, input wire [NP*2-1:0] wq_epoch,
  input  wire [NP*OW-1:0] eg_count, input wire [NP*NO*WB*8-1:0] eg_data, output wire [NP*OW-1:0] eg_take,
  output wire [NP-1:0] k_valid, output wire [NP*8-1:0] k_id, output wire [NP*2-1:0] k_epoch,
  // status and observation (nothing here feeds back). st_illegal: a request with no words, a misaligned address or a request that leaves the capacity was accepted (sticky, per port)
  output wire [NP-1:0] st_illegal,
  output wire [NP*8-1:0] o_rout, output wire [NP*8-1:0] o_wout, output wire [NP*(TGW+1)-1:0] o_rocc, output wire [NP*(TGW+1)-1:0] o_rinfl, output wire [NP*(FPW+1)-1:0] o_wfifo,
  output wire [NP-1:0] o_rwwin, output wire [NP-1:0] o_rwarb, output wire [NP-1:0] o_rwlink, output wire [NP-1:0] o_wwarb, output wire [NP-1:0] es_fifo, output wire [NP-1:0] es_nohdr,
  output wire [NP*NLR-1:0] ob_rvalid, output wire [NP*NLR-1:0] ob_rgrant, output wire [NP*NLW-1:0] ob_wvalid, output wire [NP*NLW-1:0] ob_wgrant,
  output wire [NP*NLW*AW-1:0] ob_waddr, output wire [NP*NLW*MKW-1:0] ob_wmask,
  output wire [NB-1:0] b_rd, output wire [NB-1:0] b_wr, output wire [NB*2*NP-1:0] b_req, output wire [NB*2*NP-1:0] b_gnt
);
  localparam TR = NP * NLR, TW = NP * NLW;
  wire [TR-1:0] lq_valid, lq_grant, ls_valid; wire [TR*AW-1:0] lq_addr; wire [TR*TGW-1:0] lq_tag, ls_tag; wire [TR*WB*8-1:0] ls_data;
  wire [TW-1:0] lw_valid, lw_grant; wire [TW*AW-1:0] lw_addr; wire [TW*WB*8-1:0] lw_data; wire [TW*MKW-1:0] lw_mask; wire [NP*FWW-1:0] lw_first;
  wire [NP-1:0] ill_r, ill_w; reg [NP-1:0] ill_x;
  genvar gp;
  generate
    for (gp = 0; gp < NP; gp = gp + 1) begin : g_port
      l1_rd #(.WB(WB), .NI(NI), .NLR(NLR), .RQ(RQ), .RB(RB), .AW(AW)) u_rd (.clk(clk), .rst_n(rst_n), .cfg_iw(cfg_iw[gp*IW +: IW]), .cfg_rmax(cfg_rmax[gp*8 +: 8]),
        .rq_valid(rq_valid[gp]), .rq_ready(rq_ready[gp]), .rq_addr(rq_addr[gp*32 +: 32]), .rq_words(rq_words[gp*16 +: 16]), .rq_last(rq_last[gp*LBW +: LBW]),
        .ig_count(ig_count[gp*IW +: IW]), .ig_data(ig_data[gp*NI*WB*8 +: NI*WB*8]), .ig_take(ig_take[gp*IW +: IW]),
        .lq_valid(lq_valid[gp*NLR +: NLR]), .lq_addr(lq_addr[gp*NLR*AW +: NLR*AW]), .lq_tag(lq_tag[gp*NLR*TGW +: NLR*TGW]), .lq_grant(lq_grant[gp*NLR +: NLR]),
        .ls_valid(ls_valid[gp*NLR +: NLR]), .ls_tag(ls_tag[gp*NLR*TGW +: NLR*TGW]), .ls_data(ls_data[gp*NLR*WB*8 +: NLR*WB*8]),
        .o_rout(o_rout[gp*8 +: 8]), .o_occ(o_rocc[gp*(TGW+1) +: TGW+1]), .o_infl(o_rinfl[gp*(TGW+1) +: TGW+1]), .o_wwin(o_rwwin[gp]), .o_warb(o_rwarb[gp]), .o_wlink(o_rwlink[gp]), .st_illegal(ill_r[gp]));
      l1_wr #(.WB(WB), .NO(NO), .NLW(NLW), .WQ(WQ), .WF(WF), .AW(AW), .MASKG(MASKG)) u_wr (.clk(clk), .rst_n(rst_n), .cfg_ew(cfg_ew[gp*OW +: OW]), .cfg_wmax(cfg_wmax[gp*8 +: 8]),
        .wq_valid(wq_valid[gp]), .wq_ready(wq_ready[gp]), .wq_addr(wq_addr[gp*32 +: 32]), .wq_words(wq_words[gp*16 +: 16]), .wq_last(wq_last[gp*LBW +: LBW]), .wq_id(wq_id[gp*8 +: 8]), .wq_epoch(wq_epoch[gp*2 +: 2]),
        .eg_count(eg_count[gp*OW +: OW]), .eg_data(eg_data[gp*NO*WB*8 +: NO*WB*8]), .eg_take(eg_take[gp*OW +: OW]),
        .k_valid(k_valid[gp]), .k_id(k_id[gp*8 +: 8]), .k_epoch(k_epoch[gp*2 +: 2]),
        .lw_valid(lw_valid[gp*NLW +: NLW]), .lw_addr(lw_addr[gp*NLW*AW +: NLW*AW]), .lw_data(lw_data[gp*NLW*WB*8 +: NLW*WB*8]), .lw_mask(lw_mask[gp*NLW*MKW +: NLW*MKW]), .lw_first(lw_first[gp*FWW +: FWW]),
        .lw_grant(lw_grant[gp*NLW +: NLW]),
        .o_wout(o_wout[gp*8 +: 8]), .o_fifo(o_wfifo[gp*(FPW+1) +: FPW+1]), .es_fifo(es_fifo[gp]), .es_nohdr(es_nohdr[gp]), .o_warb(o_wwarb[gp]), .st_illegal(ill_w[gp]));
      // the range check: the channels wrap addresses at the capacity; a request that leaves it is reported here
      wire [32:0] r_end = {1'b0, rq_addr[gp*32 +: 32] >> $clog2(WB)} + {17'd0, rq_words[gp*16 +: 16]};
      wire [32:0] w_end = {1'b0, wq_addr[gp*32 +: 32] >> $clog2(WB)} + {17'd0, wq_words[gp*16 +: 16]};
      always @(posedge clk or negedge rst_n) if (!rst_n) ill_x[gp] <= 1'b0;
        else if ((rq_valid[gp] && rq_ready[gp] && r_end > NB * DEPTH) || (wq_valid[gp] && wq_ready[gp] && w_end > NB * DEPTH)) ill_x[gp] <= 1'b1;
    end
  endgenerate
  assign st_illegal = ill_r | ill_w | ill_x;
  l1_xbar #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .MASKG(MASKG), .TP(TP), .RLAT(RLAT), .NP(NP), .NLR(NLR), .NLW(NLW), .TGW(TGW), .POL(POL), .BND(BND)) u_x (.clk(clk), .rst_n(rst_n),
    .rq_valid(lq_valid), .rq_addr(lq_addr), .rq_tag(lq_tag), .rq_grant(lq_grant), .rs_valid(ls_valid), .rs_tag(ls_tag), .rs_data(ls_data),
    .wr_valid(lw_valid), .wr_addr(lw_addr), .wr_data(lw_data), .wr_mask(lw_mask), .wr_first(lw_first), .wr_grant(lw_grant), .cfg_pri(cfg_pri),
    .b_rd(b_rd), .b_wr(b_wr), .b_req(b_req), .b_gnt(b_gnt));
  assign ob_rvalid = lq_valid; assign ob_rgrant = lq_grant; assign ob_wvalid = lw_valid; assign ob_wgrant = lw_grant; assign ob_waddr = lw_addr; assign ob_wmask = lw_mask;
endmodule
