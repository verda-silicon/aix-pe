// Fixed-window accumulator to binary32: value = acc * 2^ebase, rounded to nearest even once; subnormals and overflow
// handled; sticky special flags override. Bit-exact to model/aixv2/numerics.py round_f32. Combinational.
module win2f32 #(parameter W = 48) (
  input  wire signed [W-1:0] acc, input wire signed [10:0] ebase,
  input  wire f_nan, input wire f_pinf, input wire f_ninf,
  output reg  [31:0] y
);
  wire          sgn = acc[W-1];
  wire [W-1:0]  mag = sgn ? (~acc + 1'b1) : acc;
  integer i;
  reg [6:0]  msb;
  reg signed [11:0] e, lsb_exp, sh;
  reg [W+23:0] wide;
  reg [24:0] q;
  reg guard, sticky;
  reg [W-1:0] below;
  always @* begin
    msb = 7'd0;
    for (i = 0; i < W; i = i + 1) if (mag[i]) msb = i[6:0];
    e = ebase + $signed({5'b0, msb});
    lsb_exp = (e - 12'sd23 > -12'sd149) ? (e - 12'sd23) : -12'sd149;
    sh = lsb_exp - ebase;
    q = 25'b0; guard = 1'b0; sticky = 1'b0; below = {W{1'b0}}; wide = {(W+24){1'b0}};
    if (sh <= 0) begin
      wide = {{24{1'b0}}, mag} << (-sh);
      q = wide[24:0];
    end else if (sh > W) begin
      q = 25'b0; guard = 1'b0; sticky = |mag;
    end else begin
      wide = {{24{1'b0}}, mag} >> sh;
      q = wide[24:0];
      guard = mag[sh - 1];
      below = mag & ((({{(W-1){1'b0}}, 1'b1}) << (sh - 1)) - 1'b1);
      sticky = |below;
    end
    if (guard && (sticky || q[0])) q = q + 25'd1;
    if (q[24]) begin q = q >> 1; lsb_exp = lsb_exp + 12'sd1; end
    if (f_nan || (f_pinf && f_ninf))      y = 32'h7FC00000;
    else if (f_pinf)                      y = 32'h7F800000;
    else if (f_ninf)                      y = 32'hFF800000;
    else if (mag == {W{1'b0}})            y = 32'h00000000;
    else if (e > 12'sd127 || (lsb_exp + 12'sd23) > 12'sd127) y = {sgn, 8'hFF, 23'b0};
    else if (q[23])                       y = {sgn, lsb_exp[7:0] + 8'd150, q[22:0]};   // exponent field = lsb_exp + 23 + 127
    else                                  y = {sgn, 8'h00, q[22:0]};
  end
endmodule
