// PE-2 Stage 4.2 (docs/283, SA-1): STALL INVARIANCE of the accumulator cell rtl/matrix/mx_cell.v (pinned, unmodified) at W = 56. Two copies A and B start in the SAME
// arbitrary state (no reset). A is enabled in cycle 0 with the operand bundle x and disabled in cycle 1; B is disabled in cycle 0 and enabled in cycle 1 with the SAME x.
//   s_hold   a disabled cycle changes no register of the cell (accumulator, flags, operand and valid / first registers)
//   s_shift  after the two cycles A and B are in the same state: the same enabled term, taken one cycle later, gives the same result
// With the determinism of the cell (one RTL module, the same inputs) the two lemmas give, by induction over enabled cycles, that two schedules presenting the same sequence of
// enabled inputs leave the cell in the same state after the same number of enabled cycles, whatever the stalls between them. Verification harness: no functional RTL.
module cell_stall #(parameter W = 56) (input wire clk, input wire en_a, input wire en_b, input wire [18:0] a_in, input wire [18:0] b_in, input wire v_in, input wire first_in);
  wire [18:0] aq_a, bq_a, aq_b, bq_b; wire v_a, f_a, v_b, f_b; wire signed [W-1:0] acc_a, acc_b; wire n_a, p_a, m_a, n_b, p_b, m_b;
  reg [1:0] cyc = 2'd0; always @(posedge clk) if (cyc != 2'd3) cyc <= cyc + 2'd1;
  reg [18:0] a0, b0; reg v0, f0; always @(posedge clk) if (cyc == 2'd0) begin a0 <= a_in; b0 <= b_in; v0 <= v_in; f0 <= first_in; end      // x, presented to A in cycle 0, to B in cycle 1
  wire [18:0] ab = (cyc == 2'd1) ? a0 : a_in, bb = (cyc == 2'd1) ? b0 : b_in; wire vb = (cyc == 2'd1) ? v0 : v_in, fb = (cyc == 2'd1) ? f0 : first_in;
  wire rst_n = 1'b1;
  mx_cell #(.W(W), .S(24)) ua (.clk(clk), .rst_n(rst_n), .en(en_a), .a_in(a_in), .b_in(b_in), .v_in(v_in), .first_in(first_in),
                               .a_q(aq_a), .b_q(bq_a), .v_q(v_a), .first_q(f_a), .acc(acc_a), .f_nan(n_a), .f_pinf(p_a), .f_ninf(m_a));
  mx_cell #(.W(W), .S(24)) ub (.clk(clk), .rst_n(rst_n), .en(en_b), .a_in(ab), .b_in(bb), .v_in(vb), .first_in(fb),
                               .a_q(aq_b), .b_q(bq_b), .v_q(v_b), .first_q(f_b), .acc(acc_b), .f_nan(n_b), .f_pinf(p_b), .f_ninf(m_b));
  wire [W+42:0] st_a = {aq_a, bq_a, v_a, f_a, acc_a, n_a, p_a, m_a}, st_b = {aq_b, bq_b, v_b, f_b, acc_b, n_b, p_b, m_b};
  reg [W+42:0] st_a_q, st_b_q; always @(posedge clk) begin st_a_q <= st_a; st_b_q <= st_b; end
  always @(posedge clk) begin
    a_rst:   assume (rst_n);                                                    // no reset: from an arbitrary state
    a_eq:    assume (cyc != 2'd0 || st_a == st_b);                              // the same arbitrary state in cycle 0
    a_sched: assume ((cyc != 2'd0 || (en_a && !en_b)) && (cyc != 2'd1 || (!en_a && en_b)));     // A enabled in cycle 0 only, B in cycle 1 only
    if (cyc == 2'd1) s_hold: assert (st_b == st_b_q);                           // B, disabled in cycle 0 from the arbitrary state, has changed nothing
    if (cyc == 2'd2) s_shift: assert (st_a == st_b);
    if (cyc == 2'd2) s_acc: assert (acc_a == acc_b);
`ifdef S42_CANARY
    if (cyc == 2'd1) p_canary: assert (st_a == st_b);                            // deliberately false: after cycle 0 only A has taken the term
`endif
    if (cyc == 2'd2) c_term: cover (v0 && !f0 && acc_b != st_b_q[W+2:3]);           // B accumulated a (non-first) term in cycle 1
  end
endmodule
