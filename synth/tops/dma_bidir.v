// SYNTHESIS WRAPPER (PE-1.3, synth/pe1_3.py): the bidirectional DMA without the memory: candidate C ingress + rtl/dma/l0_dma.v (into L0) and
// rtl/dma/l0_dma_out.v (out of L0), side by side as in rtl/matrix_subsystem_top.sv. The two directions share nothing but the clock.
module dma_bidir #(parameter NB = 8, parameter WB = 64, parameter DEPTH = 512, parameter AWD = 12, parameter NWL = 4, parameter QW = 16, parameter NI = 4, parameter ISS = 0, parameter NLO = 4, parameter ORW = 16,
                   parameter EGQ = 0, parameter NO = 4, parameter TGW = 4,
                   parameter IW = $clog2(NI + 1), parameter CW = $clog2(QW + 1), parameter DCW = $clog2(NWL + 1), parameter OW = $clog2(NO + 1), parameter LBW = $clog2(WB + 1), parameter SCW = $clog2(ORW + 1)) (
  input wire clk, input wire rst_n, input wire [IW-1:0] cfg_pw, input wire [DCW-1:0] cfg_dmalanes, input wire [1:0] cfg_epoch,
  input wire [IW-1:0] ig_count, input wire [NI*WB*8-1:0] ig_data, output wire [IW-1:0] ig_take, output wire [CW-1:0] ig_free, output wire [CW-1:0] ig_level,
  input wire dt_valid, output wire dt_ready, input wire [AWD-1:0] dt_base, input wire [15:0] dt_words, input wire [3:0] dt_glg, input wire [7:0] dt_g0,
  output wire [NWL-1:0] w_valid, output wire [NWL*AWD-1:0] w_addr, output wire [NWL*WB*8-1:0] w_data, output wire [NWL*WB-1:0] w_mask, input wire [NWL-1:0] w_grant, output wire dm_done, output wire dm_busy,
  input wire ot_valid, output wire ot_ready, output wire ot_err, input wire [AWD-1:0] ot_base, input wire [15:0] ot_words, input wire [LBW-1:0] ot_last, input wire [3:0] ot_glg, input wire [7:0] ot_g0, input wire [31:0] ot_l1, input wire [7:0] ot_id,
  output wire [NLO-1:0] rq_valid, output wire [NLO*AWD-1:0] rq_addr, output wire [NLO*TGW-1:0] rq_tag, input wire [NLO-1:0] rq_grant, input wire [NLO-1:0] rs_valid, input wire [NLO*TGW-1:0] rs_tag, input wire [NLO*WB*8-1:0] rs_data,
  output wire oh_valid, input wire oh_ready, output wire [31:0] oh_addr, output wire [15:0] oh_words, output wire [LBW-1:0] oh_last, output wire [7:0] oh_id, output wire [1:0] oh_epoch,
  output wire [OW-1:0] eg_count, output wire [NO*WB*8-1:0] eg_data, input wire [OW-1:0] eg_take, input wire ok_valid, input wire [7:0] ok_id, input wire [1:0] ok_epoch,
  output wire od_done, output wire [7:0] od_id, output wire osr_valid, output wire [7:0] osr_id, output wire do_busy
);
  dma_in_c #(.NB(NB), .WB(WB), .AWD(AWD), .NWL(NWL), .QW(QW), .NI(NI)) u_in (.clk(clk), .rst_n(rst_n), .cfg_pw(cfg_pw), .cfg_dmalanes(cfg_dmalanes), .ig_count(ig_count), .ig_data(ig_data), .ig_take(ig_take), .ig_free(ig_free), .ig_level(ig_level),
    .dt_valid(dt_valid), .dt_ready(dt_ready), .dt_base(dt_base), .dt_words(dt_words), .dt_glg(dt_glg), .dt_g0(dt_g0), .w_valid(w_valid), .w_addr(w_addr), .w_data(w_data), .w_mask(w_mask), .w_grant(w_grant), .dm_done(dm_done), .dm_busy(dm_busy));
  wire [SCW-1:0] n0, n1; wire n2, n3, n4; wire [SCW+7:0] n5;
  l0_dma_out #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .AWD(AWD), .NLO(NLO), .ISS(ISS), .ORW(ORW), .EGQ(EGQ), .NO(NO), .TGW(TGW)) u_out (.clk(clk), .rst_n(rst_n), .cfg_epoch(cfg_epoch),
    .t_valid(ot_valid), .t_ready(ot_ready), .t_err(ot_err), .t_base(ot_base), .t_words(ot_words), .t_last(ot_last), .t_glg(ot_glg), .t_g0(ot_g0), .t_l1(ot_l1), .t_id(ot_id),
    .rq_valid(rq_valid), .rq_addr(rq_addr), .rq_tag(rq_tag), .rq_grant(rq_grant), .rs_valid(rs_valid), .rs_tag(rs_tag), .rs_data(rs_data),
    .h_valid(oh_valid), .h_ready(oh_ready), .h_addr(oh_addr), .h_words(oh_words), .h_last(oh_last), .h_id(oh_id), .h_epoch(oh_epoch), .e_count(eg_count), .e_data(eg_data), .e_take(eg_take),
    .k_valid(ok_valid), .k_id(ok_id), .k_epoch(ok_epoch), .d_valid(od_done), .d_id(od_id), .sr_valid(osr_valid), .sr_id(osr_id), .busy(do_busy), .o_occ(n0), .o_resv(n1), .o_cwait(n2), .o_drop(n3), .o_kerr(n4), .o_eglevel(n5));
endmodule
