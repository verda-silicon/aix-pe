// PE-2 proof decomposition (docs/163), lemma CELLCTL: the valid / first registers of the abstraction's cell (cell_ctl.vh) equal those of the REAL pinned
// mx_cell at W = 48 and at W = 56, for all inputs, at all times (reset in the first cycle, or free). Verification harness: no functional RTL.
module mx_cell_abs #(parameter W = 48) (
  input  wire clk, input wire rst_n, input wire en,
  input  wire [18:0] a_in, input wire [18:0] b_in, input wire v_in, input wire first_in,
  output wire [18:0] a_q, output wire [18:0] b_q, output wire v_q, output wire first_q,
  output wire signed [W-1:0] acc, output wire f_nan, output wire f_pinf, output wire f_ninf
);
`include "formal/pe2_pd/cell_ctl.vh"
endmodule
module cellctl_eq (input wire clk, input wire rst_n, input wire en, input wire [18:0] a_in, input wire [18:0] b_in, input wire v_in, input wire first_in);
  wire v48, f48, v56, f56, va, fa;
  mx_cell #(.W(48), .S(24)) r48 (.clk(clk), .rst_n(rst_n), .en(en), .a_in(a_in), .b_in(b_in), .v_in(v_in), .first_in(first_in), .v_q(v48), .first_q(f48));
  mx_cell #(.W(56), .S(24)) r56 (.clk(clk), .rst_n(rst_n), .en(en), .a_in(a_in), .b_in(b_in), .v_in(v_in), .first_in(first_in), .v_q(v56), .first_q(f56));
  mx_cell_abs #(.W(48)) ab (.clk(clk), .rst_n(rst_n), .en(en), .a_in(a_in), .b_in(b_in), .v_in(v_in), .first_in(first_in), .v_q(va), .first_q(fa));
  reg init = 1'b1;
  always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin
    a_reset: assume (!init || !rst_n);                   // reset in the first cycle; afterwards free
    if (!init) begin
      e_v48: assert ({va, fa} == {v48, f48});
      e_v56: assert ({va, fa} == {v56, f56});
      c_set: cover (va && !fa && $past(va) && $past(fa));
`ifdef PD_CANARY
      p_canary: assert (!va);
`endif
    end
  end
endmodule
