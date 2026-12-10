// DMA refill client of the banked L0 (phase 5.2.4b, docs/55): one write client of rtl/l0/l0_banked.v.
//   A transfer descriptor names a run of LOGICAL words of an address space (first word, number of words, and the bank
//   group of the space as in rtl/l0/l0_wback.v: 2^glg consecutive banks from bank g0; glg = log2(banks), g0 = 0 is the
//   identity). The words of the transfer arrive on a source stream of up to NWL words per cycle (`s_count` offered,
//   `s_take` accepted in the same cycle, in order). Every accepted word goes into one of NWL lane registers with its
//   word address and is requested from its bank until granted; a lane that is granted in a cycle can take a new word in
//   that cycle, so an unobstructed DMA writes NWL words per cycle. Whole words only (the block image is padded).
//   `d_valid` pulses in the cycle in which the last word of a transfer is granted: from the next cycle on a read
//   returns the block. Transfers are executed in the order of their descriptors, one at a time.
// The DMA does not know what a region holds: that a transfer never overwrites an operand somebody still has to read is
// the schedule's obligation (the sequencer hands over a descriptor only when the region is free).
module l0_dma #(parameter NB = 4, parameter WB = 8, parameter AWD = 8, parameter NWL = 4, parameter DQ = 2, parameter LW = 16,
                parameter MASKG = 1, parameter MKW = WB / MASKG, parameter CW = $clog2(NWL + 1),
                parameter DQW = (DQ > 1) ? $clog2(DQ) : 1) (
  input  wire clk, input wire rst_n,
  input  wire t_valid, output wire t_ready, input wire [AWD-1:0] t_base, input wire [LW-1:0] t_words,
  input  wire [3:0] t_glg, input wire [7:0] t_g0,
  input  wire [CW-1:0] s_count, input wire [NWL*WB*8-1:0] s_data, output reg [CW-1:0] s_take,
  output wire [NWL-1:0] w_valid, output wire [NWL*AWD-1:0] w_addr, output wire [NWL*WB*8-1:0] w_data,
  output wire [NWL*MKW-1:0] w_mask, input wire [NWL-1:0] w_grant,
  output wire d_valid, output wire busy
);
  reg [AWD-1:0] qb [0:DQ-1]; reg [LW-1:0] qn [0:DQ-1]; reg [3:0] qg [0:DQ-1]; reg [7:0] qo [0:DQ-1];
  reg [DQW:0] qc; reg [DQW-1:0] qr, qw;
  assign t_ready = (qc != DQ);
  reg act; reg [AWD-1:0] cur; reg [LW-1:0] left; reg [3:0] glg; reg [7:0] g0;
  reg [NWL-1:0] lv; reg [AWD-1:0] la [0:NWL-1]; reg [WB*8-1:0] ld [0:NWL-1];
  wire [NWL-1:0] free = ~lv | w_grant;
  function [AWD-1:0] phys; input [AWD-1:0] u; input [3:0] g; input [7:0] o;
    begin phys = ((u >> g) * NB) + o + (u & ~({AWD{1'b1}} << g)); end endfunction
  integer l, k, nf;
  reg [NWL-1:0] fill; reg [31:0] kof [0:NWL-1];
  always @* begin
    nf = 0;
    for (l = 0; l < NWL; l = l + 1) nf = nf + (free[l] ? 1 : 0);
    s_take = 0;
    if (act) begin
      s_take = (s_count < nf) ? s_count : nf[CW-1:0];
      if ({{(LW-CW){1'b0}}, s_take} > left) s_take = left[CW-1:0];
    end
    k = 0; fill = {NWL{1'b0}};
    for (l = 0; l < NWL; l = l + 1) begin
      kof[l] = k;
      if (free[l] && k < s_take) begin fill[l] = 1'b1; k = k + 1; end
    end
  end
  wire done_now = act && (left == 0) && ((lv & ~w_grant) == {NWL{1'b0}});
  wire start = (!act || done_now) && (qc != 0);
  assign d_valid = done_now;
  assign busy = act || (qc != 0);
  integer i;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    qc <= 0; qr <= 0; qw <= 0; act <= 1'b0; cur <= {AWD{1'b0}}; left <= {LW{1'b0}}; glg <= 4'd0; g0 <= 8'd0; lv <= {NWL{1'b0}};
  end else begin
    if (t_valid && t_ready) begin
      qb[qw] <= t_base; qn[qw] <= t_words; qg[qw] <= t_glg; qo[qw] <= t_g0;
      qw <= (qw == DQ-1) ? {DQW{1'b0}} : qw + 1'b1;
    end
    qc <= qc + ((t_valid && t_ready) ? 1'b1 : 1'b0) - (start ? 1'b1 : 1'b0);
    if (start) begin
      act <= 1'b1; cur <= qb[qr]; left <= qn[qr]; glg <= qg[qr]; g0 <= qo[qr];
      qr <= (qr == DQ-1) ? {DQW{1'b0}} : qr + 1'b1;
    end else if (done_now) act <= 1'b0;
    else if (act) begin cur <= cur + s_take; left <= left - s_take; end
    for (i = 0; i < NWL; i = i + 1) begin
      if (fill[i]) begin lv[i] <= 1'b1; la[i] <= phys(cur + kof[i][AWD-1:0], glg, g0); ld[i] <= s_data[kof[i]*WB*8 +: WB*8]; end
      else if (w_grant[i]) lv[i] <= 1'b0;
    end
  end
  genvar gl;
  generate
    for (gl = 0; gl < NWL; gl = gl + 1) begin : g_lane
      assign w_valid[gl] = lv[gl];
      assign w_addr[gl*AWD +: AWD] = la[gl];
      assign w_data[gl*WB*8 +: WB*8] = ld[gl];
      assign w_mask[gl*MKW +: MKW] = {MKW{1'b1}};
    end
  endgenerate
endmodule
