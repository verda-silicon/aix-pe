// SYNTHESIS WRAPPER (PE-1.3, synth/pe1_3.py): the read path across the module boundary: rtl/memory/l0_banked_rx.v (arbiters, banks, response routing)
// with rtl/dma/l0_dma_out.v as its third read client. The lanes of the two other clients and the write side are ports. Used to measure the
// longest paths that cross the boundary (lane register -> bank arbiter -> grant -> issue logic -> lane register; response -> store).
module l0_read_path #(parameter NB = 8, parameter WB = 8, parameter DEPTH = 4, parameter AWD = 5, parameter RLAT = 1, parameter NL = 5, parameter RPOL = 3, parameter RBND = 16, parameter ISS = 0, parameter NLO = 4,
                      parameter ORW = 16, parameter EGQ = 0, parameter NO = 4, parameter TGW = 4, parameter NWC = 4, parameter NWL = 4,
                      parameter OW = $clog2(NO + 1), parameter LBW = $clog2(WB + 1), parameter SCW = $clog2(ORW + 1)) (
  input wire clk, input wire rst_n, input wire [1:0] cfg_epoch, input wire [5:0] rd_pri,
  input wire [2*NL-1:0] cq_valid, input wire [2*NL*AWD-1:0] cq_addr, input wire [2*NL*TGW-1:0] cq_tag, output wire [2*NL-1:0] cq_grant, output wire [2*NL-1:0] cs_valid, output wire [2*NL*TGW-1:0] cs_tag, output wire [2*NL*WB*8-1:0] cs_data,
  input wire [NWC*NWL-1:0] wr_valid, input wire [NWC*NWL*AWD-1:0] wr_addr, input wire [NWC*NWL*WB*8-1:0] wr_data, input wire [NWC*NWL*WB-1:0] wr_mask, output wire [NWC*NWL-1:0] wr_ready, input wire [NWC*2-1:0] wr_pri,
  input wire ot_valid, output wire ot_ready, output wire ot_err, input wire [AWD-1:0] ot_base, input wire [15:0] ot_words, input wire [LBW-1:0] ot_last, input wire [3:0] ot_glg, input wire [7:0] ot_g0, input wire [31:0] ot_l1, input wire [7:0] ot_id,
  output wire oh_valid, input wire oh_ready, output wire [31:0] oh_addr, output wire [15:0] oh_words, output wire [LBW-1:0] oh_last, output wire [7:0] oh_id, output wire [1:0] oh_epoch,
  output wire [OW-1:0] eg_count, output wire [NO*WB*8-1:0] eg_data, input wire [OW-1:0] eg_take, input wire ok_valid, input wire [7:0] ok_id, input wire [1:0] ok_epoch,
  output wire od_done, output wire [7:0] od_id, output wire osr_valid, output wire [7:0] osr_id, output wire do_busy
);
  localparam TL = 2 * NL + NLO;
  wire [NLO-1:0] oq_valid, oq_grant, os_valid; wire [NLO*AWD-1:0] oq_addr; wire [NLO*TGW-1:0] oq_tag, os_tag; wire [NLO*WB*8-1:0] os_data;
  wire [TL-1:0] g, v; wire [TL*TGW-1:0] t; wire [TL*WB*8-1:0] d; wire [NB-1:0] b0, b1, b2, b3; wire [NB*8-1:0] wa; wire [NB*3-1:0] r0, r1;
  l0_banked_rx #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .AWD(AWD), .RLAT(RLAT), .TP(1), .MAP(0), .NRC(2), .NL(NL), .NX(NLO), .TGW(TGW), .MASKG(1), .NWC(NWC), .NWL(NWL), .WARB(4), .RPOL(RPOL), .RBND(RBND), .WBND(16)) u_l0 (.clk(clk), .rst_n(rst_n),
    .rq_valid({oq_valid, cq_valid}), .rq_addr({oq_addr, cq_addr}), .rq_tag({oq_tag, cq_tag}), .rq_grant(g), .rs_valid(v), .rs_tag(t), .rs_data(d), .rd_pri(rd_pri),
    .wr_valid(wr_valid), .wr_addr(wr_addr), .wr_data(wr_data), .wr_mask(wr_mask), .wr_ready(wr_ready), .wr_urg(1'b0), .wr_pri(wr_pri), .w_age(wa), .b_rd(b0), .b_wr(b1), .b_conf(b2), .b_wwc(b3), .b_rreq(r0), .b_rgnt(r1));
  assign cq_grant = g[2*NL-1:0]; assign cs_valid = v[2*NL-1:0]; assign cs_tag = t[2*NL*TGW-1:0]; assign cs_data = d[2*NL*WB*8-1:0];
  assign oq_grant = g[TL-1 -: NLO]; assign os_valid = v[TL-1 -: NLO]; assign os_tag = t[TL*TGW-1 -: NLO*TGW]; assign os_data = d[TL*WB*8-1 -: NLO*WB*8];
  wire [SCW-1:0] n0, n1; wire n2, n3, n4; wire [SCW+7:0] n5;
  l0_dma_out #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .AWD(AWD), .NLO(NLO), .ISS(ISS), .ORW(ORW), .EGQ(EGQ), .NO(NO), .TGW(TGW)) u_out (.clk(clk), .rst_n(rst_n), .cfg_epoch(cfg_epoch),
    .t_valid(ot_valid), .t_ready(ot_ready), .t_err(ot_err), .t_base(ot_base), .t_words(ot_words), .t_last(ot_last), .t_glg(ot_glg), .t_g0(ot_g0), .t_l1(ot_l1), .t_id(ot_id),
    .rq_valid(oq_valid), .rq_addr(oq_addr), .rq_tag(oq_tag), .rq_grant(oq_grant), .rs_valid(os_valid), .rs_tag(os_tag), .rs_data(os_data),
    .h_valid(oh_valid), .h_ready(oh_ready), .h_addr(oh_addr), .h_words(oh_words), .h_last(oh_last), .h_id(oh_id), .h_epoch(oh_epoch), .e_count(eg_count), .e_data(eg_data), .e_take(eg_take),
    .k_valid(ok_valid), .k_id(ok_id), .k_epoch(ok_epoch), .d_valid(od_done), .d_id(od_id), .sr_valid(osr_valid), .sr_id(osr_id), .busy(do_busy), .o_occ(n0), .o_resv(n1), .o_cwait(n2), .o_drop(n3), .o_kerr(n4), .o_eglevel(n5));
endmodule
