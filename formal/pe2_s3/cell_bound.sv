// PE-2 Stage 3 (docs/227, obligation F-6; acceptance A-8 part i): the accumulator of rtl/matrix/mx_cell.v (unmodified, from the pinned snapshot) is bounded by the number of
// terms since `first`, for ANY operand bundles, hence for any deficits a reference can produce. Verification harness: no functional RTL.
//   b_mag   |acc| <= n x 255^2 x 2^24, n = terms accumulated since the last `first`
//   b_dom   the value lies in the sign-extended 48-bit domain: bits W-1 .. 47 are all equal
// Assumption a_terms: at most KMAX = 128 terms between two `first`. It is the job-length invariant, which is proved for ENG-R separately (F-2); here it is ASSUMED.
module cell_bound #(parameter W = 56) (input wire clk, input wire rst_n, input wire en, input wire [18:0] a_in, input wire [18:0] b_in, input wire v_in, input wire first_in);
  wire [18:0] a_q, b_q; wire v_q, first_q; wire signed [W-1:0] acc; wire f_nan, f_pinf, f_ninf;
  mx_cell #(.W(W), .S(24)) u_cell (.clk(clk), .rst_n(rst_n), .en(en), .a_in(a_in), .b_in(b_in), .v_in(v_in), .first_in(first_in),
                                   .a_q(a_q), .b_q(b_q), .v_q(v_q), .first_q(first_q), .acc(acc), .f_nan(f_nan), .f_pinf(f_pinf), .f_ninf(f_ninf));
  reg [8:0] n;
  always @(posedge clk or negedge rst_n) if (!rst_n) n <= 9'd0; else if (en && v_in) n <= first_in ? 9'd1 : (n + 9'd1);
  reg init = 1'b1; always @(posedge clk) init <= 1'b0;
  localparam [47:0] T = 48'd65025 << 24;                          // the largest term: 255 x 255 at zero deficit
  wire signed [W+9:0] bound = $signed({1'b0, n}) * $signed({1'b0, T});
  wire signed [W+9:0] accx = acc;
  always @(posedge clk) begin
    a_reset: assume (!init || !rst_n);                             // reset in the first cycle, free afterwards
    a_terms: assume (!(en && v_in && !first_in) || n < 9'd128);
    if (rst_n) begin
      b_n:   assert (n <= 9'd128);
      b_mag: assert (accx <= bound && accx >= -bound);
      b_dom: assert (acc[W-1:47] == {(W-47){1'b0}} || acc[W-1:47] == {(W-47){1'b1}});
`ifdef S3_CANARY
      p_canary: assert (accx < $signed({1'b0, T}));               // deliberately false: one term of the largest magnitude reaches it
`endif
      c_pos: cover (n == 9'd3 && accx == bound);                  // three largest positive terms
      c_neg: cover (n == 9'd2 && accx == -bound);
    end
  end
endmodule
