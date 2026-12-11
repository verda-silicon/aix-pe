// Formal harness: the DMA write side rtl/dma/l0_dma.v against the contract monitors (formal/contracts.py; docs/18_protocol_verification.md).
// Environment (assumptions): reset first; the identity address space (glg = 0, g0 = 0); a descriptor names at least one word; a bank grants only a lane that asks; everything else is free:
// descriptors at any time, any source stream, any grant pattern (including never).
// Proved (assertions, inside the monitors): RV2 / RV3 on every write lane (a word, its address and its data are held until granted);
// CT1 / CT2 on the source stream (never takes more than offered or than it has lanes); CP1 to CP4 (completion exactly with the last commit).
module dma_contract #(parameter NB = 2, parameter WB = 1, parameter AWD = 3, parameter NWL = 2, parameter DQ = 2, parameter LW = 3) (
  input wire clk, input wire rst_n,
  input wire t_valid, input wire [AWD-1:0] t_base, input wire [LW-1:0] t_words, input wire [3:0] t_glg, input wire [7:0] t_g0,
  input wire [1:0] s_count, input wire [NWL*WB*8-1:0] s_data, input wire [NWL-1:0] w_grant
);
  localparam CW = $clog2(NWL + 1);
  wire t_ready, d_valid, busy; wire [CW-1:0] s_take; wire [NWL-1:0] w_valid; wire [NWL*AWD-1:0] w_addr; wire [NWL*WB*8-1:0] w_data; wire [NWL*WB-1:0] w_mask;
  l0_dma #(.NB(NB), .WB(WB), .AWD(AWD), .NWL(NWL), .DQ(DQ), .LW(LW), .MASKG(1)) dut (.clk(clk), .rst_n(rst_n), .t_valid(t_valid), .t_ready(t_ready), .t_base(t_base), .t_words(t_words), .t_glg(t_glg), .t_g0(t_g0),
    .s_count(s_count[CW-1:0]), .s_data(s_data), .s_take(s_take), .w_valid(w_valid), .w_addr(w_addr), .w_data(w_data), .w_mask(w_mask), .w_grant(w_grant), .d_valid(d_valid), .busy(busy));
  reg past = 1'b0;
  always @(posedge clk) past <= 1'b1;
  always @* begin
    assume (rst_n == past);
    assume (!t_valid || t_words != 0);
    assume ((w_grant & ~w_valid) == {NWL{1'b0}});
    assume (s_count <= NWL);
    assume (t_glg == 4'd0 && t_g0 == 8'd0);      // restriction for tractability: the identity address space (the region mapping is a multiplication; it is not part of what is proved here)
  end
  genvar g;
  generate
    for (g = 0; g < NWL; g = g + 1) begin : g_lane
      rv_monitor #(.W(AWD + WB*8)) m (.clk(clk), .rst_n(rst_n), .valid(w_valid[g]), .ready(w_grant[g]), .payload({w_addr[g*AWD +: AWD], w_data[g*WB*8 +: WB*8]}), .viol(), .transfers());
    end
  endgenerate
  always @(posedge clk) if (rst_n) begin
    assert (s_take <= s_count[CW-1:0]);
    assert (s_take <= NWL);
  end
  completion_monitor #(.NWL(NWL), .LW(LW), .DQ(DQ), .QD(DQ + 2)) cm (.clk(clk), .rst_n(rst_n), .t_valid(t_valid), .t_ready(t_ready), .t_words(t_words), .w_valid(w_valid), .w_grant(w_grant), .done(d_valid),
    .viol(), .accepted(), .completed(), .committed_words());
endmodule
