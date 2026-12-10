// Matrix cell: fixed-window BF16 multiply-accumulate (model/aixv2/numerics.py fixwin, W = 48, S = 24), systolic.
// a travels right, b travels down; the valid / first flags travel with a. The product of the 8-bit significands is placed
// S bits up when both operands sit at their block maxima and shifted right by the sum of the two exponent deficits;
// bits falling below the window are truncated toward zero. Special operands set sticky flags.
// Operand bundle [18:0]: {sgn, m[7:0], d[5:0] (deficit, saturated at 63), nan, inf, zero, 1'b0}
module mx_cell #(parameter W = 48, parameter S = 24) (
  input  wire clk, input wire rst_n, input wire en,
  input  wire [18:0] a_in, input wire [18:0] b_in, input wire v_in, input wire first_in,
  output reg  [18:0] a_q, output reg [18:0] b_q, output reg v_q, output reg first_q,
  output reg  signed [W-1:0] acc, output reg f_nan, output reg f_pinf, output reg f_ninf
);
  wire        sa = a_in[18], sb = b_in[18];
  wire [7:0]  ma = a_in[17:10], mb = b_in[17:10];
  wire [5:0]  da = a_in[9:4], db = b_in[9:4];
  wire        a_nan = a_in[3], a_inf = a_in[2], a_zero = a_in[1];
  wire        b_nan = b_in[3], b_inf = b_in[2], b_zero = b_in[1];
  wire [6:0]  d = da + db;
  wire [15:0] p = ma * mb;
  wire [39:0] up = {24'b0, p} << (7'd24 - d);                    // d <= S: left shift by S - d
  wire [6:0]  rs = d - 7'd24;
  wire [15:0] dn = (rs >= 7'd16) ? 16'b0 : (p >> rs[3:0]);       // d > S: truncate toward zero
  wire [39:0] mag = (d <= 7'd24) ? up : {24'b0, dn};
  wire signed [W-1:0] term = (sa ^ sb) ? -$signed({{(W-40){1'b0}}, mag}) : $signed({{(W-40){1'b0}}, mag});
  wire t_nan = a_nan | b_nan | (a_inf & b_zero) | (a_zero & b_inf);
  wire t_inf = (a_inf | b_inf) & ~t_nan;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    a_q <= 19'b0; b_q <= 19'b0; v_q <= 1'b0; first_q <= 1'b0; acc <= {W{1'b0}}; f_nan <= 1'b0; f_pinf <= 1'b0; f_ninf <= 1'b0;
  end else if (en) begin
    a_q <= a_in; b_q <= b_in; v_q <= v_in; first_q <= first_in;
    if (v_in) begin
      acc    <= (first_in ? {W{1'b0}} : acc) + term;
      f_nan  <= (first_in ? 1'b0 : f_nan)  | t_nan;
      f_pinf <= (first_in ? 1'b0 : f_pinf) | (t_inf & ~(sa ^ sb));
      f_ninf <= (first_in ? 1'b0 : f_ninf) | (t_inf &  (sa ^ sb));
    end
  end
endmodule
