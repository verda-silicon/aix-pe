// PE-2 final targeted formal activity (docs/171), check CELLRST: formal/pe2_s2/cell_eq.sv with ONE change, the reset assumption (reset free after the first cycle).
// PE-2 stage 2 (docs/139): the matrix cell mx_cell at W = 56 against W = 48, both the UNMODIFIED pinned module, same inputs, S = 24.
// Relation proved inductive: the 56-bit accumulator is the sign extension of the 48-bit one, flags and systolic registers are equal, and the
// 48-bit accumulator is within n x T of zero, n = terms accumulated since `first` (ghost), T = 65,025 x 2^24 the largest term magnitude.
// Environment assumption a_terms: at most 128 terms between two `first` (the engine's job contract K <= KMAX <= 128); 128 x T < 2^47.
// S2_B56 (one cell, W = 56): the same bound with at most 32,768 terms; 32,768 x T < 2^55. A capacity statement about the widened accumulator only.
// A verification harness: no functional RTL.
module cell_eq_rst (input wire clk, input wire rst_n, input wire en, input wire [18:0] a_in, input wire [18:0] b_in, input wire v_in, input wire first_in);
  localparam signed [57:0] T = 58'sd65025 <<< 24;
`ifdef S2_B56
  localparam [16:0] NMAX = 17'd32768;
`else
  localparam [16:0] NMAX = 17'd128;
`endif
  reg [16:0] n;                                          // ghost: terms accumulated since `first` (or since reset)
  always @(posedge clk or negedge rst_n) if (!rst_n) n <= 17'd0; else if (en && v_in) n <= first_in ? 17'd1 : n + 17'd1;
  wire signed [57:0] lim = $signed({1'b0, n}) * T;
  reg init = 1'b1;
  always @(posedge clk) init <= 1'b0;
  wire [18:0] aq56, bq56; wire vq56, fq56, nan56, pinf56, ninf56; wire signed [55:0] acc56;
  mx_cell #(.W(56), .S(24)) c56 (.clk(clk), .rst_n(rst_n), .en(en), .a_in(a_in), .b_in(b_in), .v_in(v_in), .first_in(first_in),
                                 .a_q(aq56), .b_q(bq56), .v_q(vq56), .first_q(fq56), .acc(acc56), .f_nan(nan56), .f_pinf(pinf56), .f_ninf(ninf56));
`ifndef S2_B56
  wire [18:0] aq48, bq48; wire vq48, fq48, nan48, pinf48, ninf48; wire signed [47:0] acc48;
  mx_cell #(.W(48), .S(24)) c48 (.clk(clk), .rst_n(rst_n), .en(en), .a_in(a_in), .b_in(b_in), .v_in(v_in), .first_in(first_in),
                                 .a_q(aq48), .b_q(bq48), .v_q(vq48), .first_q(fq48), .acc(acc48), .f_nan(nan48), .f_pinf(pinf48), .f_ninf(ninf48));
`endif
  always @(posedge clk) begin
    a_reset: assume (!init || !rst_n);                   // reset in the first cycle; afterwards rst_n is FREE: a reset may come at any time, also in the middle of a job
    a_terms: assume (!(en && v_in && !first_in) || n < NMAX);
    if (!init) begin
      g_n: assert (n <= NMAX);
`ifdef S2_B56
      g_bound56: assert ($signed({{2{acc56[55]}}, acc56}) <= lim && $signed({{2{acc56[55]}}, acc56}) >= -lim);
      c_neg:  cover (n == 17'd3 && acc56[55]);
      c_first: cover (n == 17'd1 && $past(n) == 17'd2 && acc56 != 56'd0);
`else
      e_acc:   assert (acc56 == {{8{acc48[47]}}, acc48});
      e_flags: assert ({nan56, pinf56, ninf56} == {nan48, pinf48, ninf48});
      e_pipe:  assert ({aq56, bq56, vq56, fq56} == {aq48, bq48, vq48, fq48});
      g_bound48: assert ($signed({{10{acc48[47]}}, acc48}) <= lim && $signed({{10{acc48[47]}}, acc48}) >= -lim);
      c_neg:   cover (n == 17'd3 && acc48[47]);
      c_first: cover (n == 17'd1 && $past(n) == 17'd2 && acc48 != 48'd0);           // a second job restarts the accumulator
      c_flag:  cover (nan48 && n == 17'd2);
`ifdef S2_CANARY
      p_canary: assert (!acc48[47]);                     // deliberately false: the accumulator can be negative. Must be FOUND
`endif
`endif
    end
  end
endmodule
