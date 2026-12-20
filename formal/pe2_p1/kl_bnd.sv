// PE-2 Stage 4.11 (owner's decision docs/327 S410-2; preregistration docs/328): the BOUNDARY observer of the structural-first KL-1 / KL-2 construction, inserted by
// tools/pe2_s411_formal.py into the flattened two-copy model of formal/pe2_p1/kl_top.sv (unchanged). sa / sb: every register bit of u0 / u1, paired by name (as
// formal/pe2_p1/kl_obs.sv); acca / accb: the engines' acceptance wires u0.acc / u1.acc (the cut of the structural comparison); ra / rb: st_refused of u0 / u1; lg, st, rdy:
// as kl_obs.sv. Only cycle 0 is asserted (`if (init)`; read at solver step 1, erratum E-7): the lemmas are one-cycle relations of an ARBITRARY equal state pair,
// which the composition (docs/328 section 3) applies to every equal pair.
//   b_acc   the two acceptance vectors are equal
//   b_ref   P1_KL1: st_refused is equal; otherwise: st_refused is equal for every partition whose start is legal (lg)
//   b_uref  (not P1_KL1) a start presented to a ready partition with an illegal shape is refused by u0 (the original u_ref statement)
// It drives nothing. Verification harness: no functional RTL.
module kl_bnd #(parameter NS = 1) (input wire clk, input wire [NS-1:0] sa, input wire [NS-1:0] sb, input wire [1:0] acca, input wire [1:0] accb,
  input wire [1:0] ra, input wire [1:0] rb, input wire [1:0] lg, input wire [1:0] st, input wire [1:0] rdy);
  reg init = 1'b1; always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin
    if (init) a_seq: assume (sa == sb);
    if (init) b_acc: assert (acca == accb);
`ifdef P1_KL1
    if (init) b_ref: assert (ra == rb);
`else
    if (init) b_ref: assert ((ra & lg) == (rb & lg));
    if (init) b_uref: assert ((~(st & rdy & ~lg) | ra) == 2'b11);
`endif
  end
endmodule
