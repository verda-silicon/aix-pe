// PE-2 Stage 4.9 P1a (docs/317, docs/318): observer of formal/pe2_p1/kl_top.sv, inserted by tools/pe2_p1_formal.py into the flattened two-copy model.
// sa / sb: every register bit of u0 / u1, paired by name (the runner refuses an unpaired or unnamed register bit). oa / ob: every control, status, refinement and product
// output of u0 / u1 except the result data (out_data, out1_data: free under the control abstraction) and st_refused, which is compared separately: ra / rb with the
// legality mask lg (bit p: the start of p is inside the NA-K shape domain). st / rdy: the presented starts and u0's ready.
// Cycle 0: the two copies' states are EQUAL (any equal state, not reset only: a one-step relational check). Asserted in cycles 0 and 1 (solver steps 1 and 2, erratum E-7):
//   u_state  the states stay equal
//   u_out    the outputs are equal, and st_refused is equal for every partition whose start is legal
//   u_ref    a start presented to a ready partition with an illegal shape is refused (KL-2; vacuous under NA-K, KL-1); not elaborated for the control P1_KL2C,
//            which must fail the frame (u_state) itself (review R-17 finding 4)
// It drives nothing. Verification harness: no functional RTL.
module kl_obs #(parameter NS = 1, parameter NO = 1) (input wire clk, input wire [NS-1:0] sa, input wire [NS-1:0] sb, input wire [NO-1:0] oa, input wire [NO-1:0] ob,
  input wire [1:0] ra, input wire [1:0] rb, input wire [1:0] lg, input wire [1:0] st, input wire [1:0] rdy);
  reg init = 1'b1; always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin
    if (init) a_seq: assume (sa == sb);
    u_state: assert (sa == sb);
    u_out: assert (oa == ob && (ra & lg) == (rb & lg));
`ifndef P1_KL2C
    u_ref: assert ((~(st & rdy & ~lg) | ra) == 2'b11);
`endif
  end
endmodule
