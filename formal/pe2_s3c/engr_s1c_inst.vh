// PE-2 Stage 3 targeted closure (owner's decision docs/230 section 6; preregistration docs/234), supporting interface assertions on the refined engine (A-9).
// This is formal/pe2_s3/engr_s1_inst.vh (committed at cb2eeb2, never run; included here unchanged) plus ONE added invariant, v_sq. Without it the set is not inductive:
// with aborts excluded by the harness (S3_NOABORT) no slot is ever squashed, but an induction step starts from an arbitrary state, and a state with a squashed valid slot
// drains rows without offering them, which the ghost does not follow. v_sq is PROVED with the others; nothing is assumed. Found by reading, before any run.
`include "formal/pe2_s3/engr_s1_inst.vh"
`ifdef S3_S1
  always @(posedge clk) if (rst_n) begin
    v_sq: assert (sq == 4'b0000);
  end
`endif
