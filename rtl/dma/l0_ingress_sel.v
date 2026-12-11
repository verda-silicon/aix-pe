// The ingress organisations of PE-1.2 behind one name and the ports of rtl/dma/l0_ingress.v (docs/22_pe1_2_ingress_dse.md).
//   ORG = 0  A  generalized FIFO (l0_ingress, the reference; unchanged)        ORG = 1  B  fixed-lane FIFO (frames of NI slots)
//   ORG = 2  C  banked circular buffer (round-robin lanes, circular)             ORG = 3  D  per-lane skid buffers (round-robin lanes, shift registers)
//   ORG = 4  E  limited lane rotation (frames of NI / 2 slots)
// Wiring only: one instance, no logic. A zero-latency selection, not an adapter: nothing is added to any path.
module l0_ingress_sel #(parameter ORG = 0, parameter WB = 8, parameter QW = 16, parameter NI = 4, parameter NO = 4,
                        parameter CW = $clog2(QW + 1), parameter IW = $clog2(NI + 1), parameter OW = $clog2(NO + 1)) (
  input  wire clk, input wire rst_n,
  input  wire [IW-1:0] cfg_pw,
  input  wire [IW-1:0] i_count, input wire [NI*WB*8-1:0] i_data, output wire [IW-1:0] i_take, output wire [CW-1:0] free,
  output wire [OW-1:0] o_count, output wire [NO*WB*8-1:0] o_data, input wire [OW-1:0] o_take, output wire [CW-1:0] level
);
  localparam NL = (NI > NO) ? NI : NO;
  generate
    if (ORG == 0) begin : g_a
      l0_ingress #(.WB(WB), .QW(QW), .NI(NI), .NO(NO)) u (.clk(clk), .rst_n(rst_n), .cfg_pw(cfg_pw), .i_count(i_count), .i_data(i_data), .i_take(i_take), .free(free), .o_count(o_count), .o_data(o_data), .o_take(o_take), .level(level));
    end else if (ORG == 1 || ORG == 4) begin : g_be
      l0_ingress_framed #(.WB(WB), .QW(QW), .NI(NI), .NO(NO), .G((ORG == 1) ? NI : ((NI > 1) ? NI / 2 : 1))) u (.clk(clk), .rst_n(rst_n), .cfg_pw(cfg_pw), .i_count(i_count), .i_data(i_data), .i_take(i_take), .free(free),
        .o_count(o_count), .o_data(o_data), .o_take(o_take), .level(level));
    end else begin : g_cd
      l0_ingress_lanes #(.WB(WB), .QW(QW), .NI(NI), .NO(NO), .STYLE((ORG == 2) ? 0 : 1), .NL(NL)) u (.clk(clk), .rst_n(rst_n), .cfg_pw(cfg_pw), .i_count(i_count), .i_data(i_data), .i_take(i_take), .free(free),
        .o_count(o_count), .o_data(o_data), .o_take(o_take), .level(level));
    end
  endgenerate
endmodule
