// PE-2 Stage 4.2 (docs/283): observer of formal/pe2_s42/m11u_top.sv, inserted by tools/pe2_s42_formal.py into the flattened model (the recipe of formal/pe2_s4/pm_obs.sv).
// pa / pb: every register bit of the observed partition P in copy u0 / u1 (the runner's classification, listed in the check's ledger line; every register of the model is
// classified as P's, Q's, shared or a verification ghost, and the build is refused otherwise); oa / ob: P's outputs; ga / gb: P's out_valid (the grant schedule).
// It drives nothing. Verification harness: no functional RTL.
module m11u_obs #(parameter NP = 1, parameter NO = 1) (input wire clk, input wire [NP-1:0] pa, input wire [NP-1:0] pb, input wire [NO-1:0] oa, input wire [NO-1:0] ob, input wire ga, input wire gb);
  reg init = 1'b1; always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin
    if (init) a_peq: assume (pa == pb);                           // cycle 0: the same P state, anything else free
    a_grant: assume (ga == gb);                                    // the same grant schedule of P
    if (!init) u_state: assert (pa == pb);                         // cycle 1: still the same P state
    u_out: assert (oa == ob);                                      // P's outputs, cycles 0 and 1
  end
endmodule
