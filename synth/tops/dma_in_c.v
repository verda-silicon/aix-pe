// SYNTHESIS WRAPPER (PE-1.3, synth/pe1_3.py): candidate C ingress (rtl/dma/l0_ingress_lanes.v) and the DMA write engine (rtl/dma/l0_dma.v) wired as in
// rtl/matrix_subsystem_top.sv, and nothing else, so that the pair can be synthesized as one block. No logic of its own beyond the lane limit of the top.
module dma_in_c #(parameter NB = 8, parameter WB = 64, parameter AWD = 12, parameter NWL = 4, parameter QW = 16, parameter NI = 4, parameter DQ = 2,
                  parameter IW = $clog2(NI + 1), parameter CW = $clog2(QW + 1), parameter DCW = $clog2(NWL + 1)) (
  input wire clk, input wire rst_n, input wire [IW-1:0] cfg_pw, input wire [DCW-1:0] cfg_dmalanes,
  input wire [IW-1:0] ig_count, input wire [NI*WB*8-1:0] ig_data, output wire [IW-1:0] ig_take, output wire [CW-1:0] ig_free, output wire [CW-1:0] ig_level,
  input wire dt_valid, output wire dt_ready, input wire [AWD-1:0] dt_base, input wire [15:0] dt_words, input wire [3:0] dt_glg, input wire [7:0] dt_g0,
  output wire [NWL-1:0] w_valid, output wire [NWL*AWD-1:0] w_addr, output wire [NWL*WB*8-1:0] w_data, output wire [NWL*WB-1:0] w_mask, input wire [NWL-1:0] w_grant,
  output wire dm_done, output wire dm_busy
);
  wire [DCW-1:0] oc, dq, tk; wire [NWL*WB*8-1:0] od;
  l0_ingress_lanes #(.WB(WB), .QW(QW), .NI(NI), .NO(NWL), .STYLE(0), .NL((NI > NWL) ? NI : NWL)) u_ing (.clk(clk), .rst_n(rst_n), .cfg_pw(cfg_pw), .i_count(ig_count), .i_data(ig_data), .i_take(ig_take), .free(ig_free),
    .o_count(oc), .o_data(od), .o_take(tk), .level(ig_level));
  assign dq = (oc < cfg_dmalanes) ? oc : cfg_dmalanes;
  l0_dma #(.NB(NB), .WB(WB), .AWD(AWD), .NWL(NWL), .DQ(DQ), .LW(16), .MASKG(1)) u_dma (.clk(clk), .rst_n(rst_n), .t_valid(dt_valid), .t_ready(dt_ready), .t_base(dt_base), .t_words(dt_words), .t_glg(dt_glg), .t_g0(dt_g0),
    .s_count(dq), .s_data(od), .s_take(tk), .w_valid(w_valid), .w_addr(w_addr), .w_data(w_data), .w_mask(w_mask), .w_grant(w_grant), .d_valid(dm_done), .busy(dm_busy));
endmodule
