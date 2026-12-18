// PE-2 Stage 3 (docs/227, obligation F-1): observer of the product machine formal/pe2_s3/f1_top.sv. Instantiated by tools/pe2_s3_formal.py inside the flattened model by one
// inserted cell; each vector is the concatenation of the nets the tool lists in the check's ledger line. It drives nothing. Verification harness: no functional RTL.
//   ao / bo   control outputs of u0 / u1        as / bs   scalar control registers       aa / ba   job registers (staging, head, slots)
//   ar / br   row-chain registers               ac / bc   column-chain registers         al / bl   valid / first registers of every cell
//   z         the refinement's own registers of the tied-off u1: they stay at zero
module f1_obs #(parameter NO = 1, parameter NS = 1, parameter NA = 1, parameter NR = 1, parameter NC = 1, parameter NL = 1, parameter NZ = 1) (
  input wire clk, input wire rst_n,
  input wire [NO-1:0] ao, input wire [NO-1:0] bo, input wire [NS-1:0] as, input wire [NS-1:0] bs, input wire [NA-1:0] aa, input wire [NA-1:0] ba,
  input wire [NR-1:0] ar, input wire [NR-1:0] br, input wire [NC-1:0] ac, input wire [NC-1:0] bc, input wire [NL-1:0] al, input wire [NL-1:0] bl,
  input wire [NZ-1:0] z, input wire d0, input wire d1, input wire md
);
  always @(posedge clk) if (rst_n) begin
    e_out:    assert (ao == bo);
    e_scalar: assert (as == bs);
    e_job:    assert (aa == ba);
    e_row:    assert (ar == br);
    e_col:    assert (ac == bc);
    e_cell:   assert (al == bl);
    e_tied:   assert (z == {NZ{1'b0}});
`ifdef S3_CANARY
    p_canary: assert (!d0);                                        // deliberately false: a job of partition 0 can complete
`endif
    c_done: cover (d0);
    c_p1:   cover (md && d1);
  end
endmodule
