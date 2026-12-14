// SIMULATION TOP - NOT HARDWARE AS A WHOLE. Unit bench of the L1 memory subsystem of PE-1.4 (docs/30, docs/32; tools/l1_unit.py):
//   hardware under test:  rtl/l1/l1_top.v (channels, interconnect, banks), with the PE-1.3 bank arbiter
//   simulation only:      one l1_link_monitor and two count / take monitors per port; a backdoor to the bank contents (word address)
module l1_unit_top #(parameter NB = 4, parameter DEPTH = 64, parameter WB = 8, parameter MASKG = 1, parameter TP = 1, parameter RLAT = 1, parameter NP = 1,
                     parameter NI = 4, parameter NO = 4, parameter NLR = 4, parameter NLW = 4, parameter RQ = 4, parameter WQ = 4, parameter RB = 16, parameter WF = 16,
                     parameter POL = 1, parameter BND = 16, parameter CV = 1, parameter ORG = 0,
                     parameter AW = (NB * DEPTH > 1) ? $clog2(NB * DEPTH) : 1, parameter TGW = (RB > 1) ? $clog2(RB) : 1, parameter IW = $clog2(NI + 1), parameter OW = $clog2(NO + 1),
                     parameter LBW = $clog2(WB + 1), parameter MKW = WB / MASKG, parameter FPW = (WF > 1) ? $clog2(WF) : 1,
                     parameter BWD = (NB > 1) ? $clog2(NB) : 1, parameter DW = (DEPTH > 1) ? $clog2(DEPTH) : 1) (
  input  wire clk, input wire rst_n,
  input  wire [NP*IW-1:0] cfg_iw, input wire [NP*OW-1:0] cfg_ew, input wire [NP*8-1:0] cfg_rmax, input wire [NP*8-1:0] cfg_wmax, input wire [NP*4-1:0] cfg_pri,
  input  wire [NP-1:0] rq_valid, output wire [NP-1:0] rq_ready, input wire [NP*32-1:0] rq_addr, input wire [NP*16-1:0] rq_words, input wire [NP*LBW-1:0] rq_last,
  output wire [NP*IW-1:0] ig_count, output wire [NP*NI*WB*8-1:0] ig_data, input wire [NP*IW-1:0] ig_take,
  input  wire [NP-1:0] wq_valid, output wire [NP-1:0] wq_ready, input wire [NP*32-1:0] wq_addr, input wire [NP*16-1:0] wq_words, input wire [NP*LBW-1:0] wq_last,
  input  wire [NP*8-1:0] wq_id, input wire [NP*2-1:0] wq_epoch,
  input  wire [NP*OW-1:0] eg_count, input wire [NP*NO*WB*8-1:0] eg_data, output wire [NP*OW-1:0] eg_take,
  output wire [NP-1:0] k_valid, output wire [NP*8-1:0] k_id, output wire [NP*2-1:0] k_epoch,
  output wire [NP-1:0] st_illegal,
  output wire [NP*8-1:0] o_rout, output wire [NP*8-1:0] o_wout, output wire [NP*(TGW+1)-1:0] o_rocc, output wire [NP*(TGW+1)-1:0] o_rinfl, output wire [NP*(FPW+1)-1:0] o_wfifo,
  output wire [NP-1:0] o_rwwin, output wire [NP-1:0] o_rwarb, output wire [NP-1:0] o_rwlink, output wire [NP-1:0] o_wwarb, output wire [NP-1:0] es_fifo, output wire [NP-1:0] es_nohdr,
  output wire [NP*NLR-1:0] ob_rvalid, output wire [NP*NLR-1:0] ob_rgrant, output wire [NP*NLW-1:0] ob_wvalid, output wire [NP*NLW-1:0] ob_wgrant,
  output wire [NB-1:0] b_rd, output wire [NB-1:0] b_wr, output wire [NB*2*NP-1:0] b_req, output wire [NB*2*NP-1:0] b_gnt,
  output wire [NP*16*8-1:0] lm_viol, output wire [NP*16*3-1:0] ct_viol,
  input  wire bd_we, input wire [31:0] bd_addr, input wire [WB*8-1:0] bd_wdata, output wire [WB*8-1:0] bd_rdata,
  // port contract version 2 (CV = 2, docs/39)
  input  wire [NP-1:0] fl_req, output wire [NP-1:0] fl_done, output wire [NP*2-1:0] p_epoch, input wire [NP*(AW+1)-1:0] cfg_wlo, input wire [NP*(AW+1)-1:0] cfg_whi,
  output wire [NP-1:0] rq_err, output wire [NP*3-1:0] rq_code, output wire [NP-1:0] wq_err, output wire [NP*3-1:0] wq_code, output wire [NP-1:0] o_open
);
  wire [NP*NLW*AW-1:0] ob_waddr; wire [NP*NLW*MKW-1:0] ob_wmask;
  l1_top #(.NB(NB), .DEPTH(DEPTH), .WB(WB), .MASKG(MASKG), .TP(TP), .RLAT(RLAT), .NP(NP), .NI(NI), .NO(NO), .NLR(NLR), .NLW(NLW), .RQ(RQ), .WQ(WQ), .RB(RB), .WF(WF), .POL(POL), .BND(BND), .CV(CV), .ORG(ORG)) u_l1 (.*);
  genvar gp, gb;
  generate
    for (gp = 0; gp < NP; gp = gp + 1) begin : g_mon
      wire [31:0] n0, n1, n2; wire [31:0] cw0, cw1; wire [15:0] vc0, vp0, vc1, vp1;
      // version 2: a refused request is not an accepted one, and a port that is not open is, for the monitor, a port in reset (clause FL-1: no ready, no word, no acknowledgment)
      l1_link_monitor #(.NI(NI), .NO(NO), .QD((RQ > WQ ? RQ : WQ) + 1)) m (.clk(clk), .rst_n(rst_n && o_open[gp]), .rq_valid(rq_valid[gp] && !rq_err[gp]), .rq_ready(rq_ready[gp]), .rq_words(rq_words[gp*16 +: 16]),
        .ig_count(ig_count[gp*IW +: IW]), .ig_take(ig_take[gp*IW +: IW]), .wq_valid(wq_valid[gp] && !wq_err[gp]), .wq_ready(wq_ready[gp]), .wq_words(wq_words[gp*16 +: 16]), .wq_id(wq_id[gp*8 +: 8]), .wq_epoch(wq_epoch[gp*2 +: 2]),
        .eg_count(eg_count[gp*OW +: OW]), .eg_take(eg_take[gp*OW +: OW]), .k_valid(k_valid[gp]), .k_id(k_id[gp*8 +: 8]), .k_epoch(k_epoch[gp*2 +: 2]),
        .lim_r((cfg_rmax[gp*8 +: 8] < RQ) ? cfg_rmax[gp*8 +: 8] : 8'(RQ)), .lim_w((cfg_wmax[gp*8 +: 8] < WQ) ? cfg_wmax[gp*8 +: 8] : 8'(WQ)), .viol(lm_viol[gp*16*8 +: 16*8]), .n_rq(n0), .n_wq(n1), .n_k(n2));
      // the read stream: the L1 is the producer (CT4); the bench is the consumer (CT1, CT2). The write stream: the L1 is the consumer.
      ct_monitor #(.NW(NI), .WB(WB), .CW(IW), .RW(IW), .CHECK_ROOM(0)) c_i (.clk(clk), .rst_n(rst_n && o_open[gp]), .count(ig_count[gp*IW +: IW]), .take(ig_take[gp*IW +: IW]), .data(ig_data[gp*NI*WB*8 +: NI*WB*8]),
        .width(IW'(NI)), .room({IW{1'b0}}), .viol_consumer(vc0), .viol_producer(vp0), .words(cw0));
      ct_monitor #(.NW(NO), .WB(WB), .CW(OW), .RW(OW), .CHECK_ROOM(0)) c_e (.clk(clk), .rst_n(rst_n && o_open[gp]), .count(eg_count[gp*OW +: OW]), .take(eg_take[gp*OW +: OW]), .data(eg_data[gp*NO*WB*8 +: NO*WB*8]),
        .width((cfg_ew[gp*OW +: OW] < NO) ? cfg_ew[gp*OW +: OW] : OW'(NO)), .room({OW{1'b0}}), .viol_consumer(vc1), .viol_producer(vp1), .words(cw1));
      assign ct_viol[gp*48 +: 48] = {vp1, vc1, vp0};      // write-stream producer (the bench), write-stream consumer (the L1), read-stream producer (the L1)
    end
    wire [WB*8-1:0] bd_q [0:NB-1];
    for (gb = 0; gb < NB; gb = gb + 1) begin : g_bd
      wire hit = (NB == 1) || (bd_addr[BWD-1:0] == gb);
      wire [31:0] ix = (NB == 1) ? bd_addr : (bd_addr >> BWD);
      always @(posedge clk) if (bd_we && hit) u_l1.u_x.g_bank[gb].u.mem[ix[DW-1:0]] <= bd_wdata;
      assign bd_q[gb] = u_l1.u_x.g_bank[gb].u.mem[ix[DW-1:0]];
    end
    assign bd_rdata = bd_q[(NB == 1) ? 0 : bd_addr[BWD-1:0]];
  endgenerate
endmodule
