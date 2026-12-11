// BEHAVIOURAL MODEL - NOT HARDWARE. A synthetic read client of the L0 interconnect for the unit bench and the screening model of PE-1.3
// (docs/26_l0_read_arbitration.md): the read traffic of a matrix operand reader or of a vector client reduced to its requests.
//   A beat is cfg_nw words at consecutive word addresses, word j on lane j; every lane asks until it is granted (a request is never
//   withdrawn). When the last lane of a beat was granted, cfg_gap idle cycles follow and the next beat starts cfg_stride words further
//   (modulo cfg_span, from cfg_base). cfg_beats = 0: without end. The data read are not used.
//   Statistics: beats completed, lane-cycles a request waited, the longest wait of one request.
module rd_traffic #(parameter NL = 4, parameter AWD = 8) (
  input  wire clk, input wire rst_n,
  input  wire cfg_en, input wire [3:0] cfg_nw, input wire [15:0] cfg_gap, input wire [AWD-1:0] cfg_base, input wire [15:0] cfg_span, input wire [15:0] cfg_stride, input wire [31:0] cfg_beats,
  output wire [NL-1:0] rq_valid, output wire [NL*AWD-1:0] rq_addr, input wire [NL-1:0] rq_grant,
  output reg [31:0] o_beats, output reg [31:0] o_wait, output reg [15:0] o_maxwait, output wire o_idle
);
  reg [NL-1:0] pend; reg [15:0] pos, gap; reg [15:0] age [0:NL-1];
  genvar g;
  generate for (g = 0; g < NL; g = g + 1) begin : g_l
    assign rq_valid[g] = pend[g];
    assign rq_addr[g*AWD +: AWD] = cfg_base + ((pos + g) % cfg_span);
  end endgenerate
  wire [NL-1:0] left = pend & ~rq_grant;
  assign o_idle = (pend == {NL{1'b0}}) && !(cfg_en && (cfg_beats == 0 || o_beats < cfg_beats));
  integer i; integer nw_; reg [15:0] mx_;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin pend <= {NL{1'b0}}; pos <= 16'd0; gap <= 16'd0; o_beats <= 32'd0; o_wait <= 32'd0; o_maxwait <= 16'd0; for (i = 0; i < NL; i = i + 1) age[i] <= 16'd0; end
  else begin
    nw_ = 0; mx_ = o_maxwait;
    for (i = 0; i < NL; i = i + 1) begin
      if (left[i]) begin age[i] <= age[i] + 16'd1; nw_ = nw_ + 1; if (age[i] + 16'd1 > mx_) mx_ = age[i] + 16'd1; end else age[i] <= 16'd0;
    end
    o_wait <= o_wait + nw_; o_maxwait <= mx_;
    if (pend != {NL{1'b0}}) begin
      pend <= left;
      if (left == {NL{1'b0}}) begin o_beats <= o_beats + 32'd1; pos <= (pos + cfg_stride) % cfg_span; gap <= cfg_gap; end
    end else if (gap != 16'd0) gap <= gap - 16'd1;
    else if (cfg_en && (cfg_beats == 0 || o_beats < cfg_beats)) pend <= (cfg_nw >= NL) ? {NL{1'b1}} : ((1 << cfg_nw) - 1);
  end
endmodule
