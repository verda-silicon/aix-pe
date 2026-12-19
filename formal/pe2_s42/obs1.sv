// PE-2 Stage 4.2 (docs/283, M-7 lemma M7-L1): observer of formal/pe2_s42/rel1_top.sv, inserted by tools/pe2_s42_formal.py into the flattened model. sa / sb: EVERY register bit of
// copy u0 / u1 (the runner's classification; every register of the model is classified, the build is refused otherwise; ghosts of the property files and Yosys process
// temporaries that are dead in the final model excepted); oa / ob: the compared outputs. It drives nothing. Verification harness: no functional RTL.
module obs1 #(parameter NS = 1, parameter NO = 1) (input wire clk, input wire [NS-1:0] sa, input wire [NS-1:0] sb, input wire [NO-1:0] oa, input wire [NO-1:0] ob);
  reg init = 1'b1; always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin
    if (init) a_seq: assume (sa == sb);                           // cycle 0: the SAME arbitrary state (satisfying the lifecycle list, assumed in each copy)
    if (!init) r_state: assert (sa == sb);                         // cycle 1: one transition with refused operations removed in u1 gives the same state
    r_out: assert (oa == ob);                                      // the compared outputs, cycles 0 and 1
  end
endmodule
