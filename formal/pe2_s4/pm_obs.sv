// PE-2 Stage 4 (docs/272, criteria M-1, M-2): observer of the product machines formal/pe2_s4/pm1_top.sv / pm2_top.sv. Instantiated by tools/pe2_s4_formal.py inside the
// flattened model by one inserted cell (the recipe of formal/pe2_s3/f1_obs.sv); each vector is the concatenation of the nets the tool lists in the check's ledger line.
// It drives nothing. Verification harness: no functional RTL.
//   ao / bo  outputs   as / bs scalar control   aa / ba job registers   ar / br row chain   ac / bc column chain   al / bl cell valid / first
//   ax / bx  refinement registers (M-2; empty in M-1)   ad / bd data reaching the launch comparison (M-2; empty in M-1)   z  u1 registers held at zero
module pm_obs #(parameter NO = 1, parameter NS = 1, parameter NA = 1, parameter NR = 1, parameter NC = 1, parameter NL = 1, parameter NX = 1, parameter ND = 1, parameter NZ = 1) (
  input wire clk, input wire rst_n,
  input wire [NO-1:0] ao, input wire [NO-1:0] bo, input wire [NS-1:0] as, input wire [NS-1:0] bs, input wire [NA-1:0] aa, input wire [NA-1:0] ba,
  input wire [NR-1:0] ar, input wire [NR-1:0] br, input wire [NC-1:0] ac, input wire [NC-1:0] bc, input wire [NL-1:0] al, input wire [NL-1:0] bl,
  input wire [NX-1:0] ax, input wire [NX-1:0] bx, input wire [ND-1:0] ad, input wire [ND-1:0] bd, input wire [NZ-1:0] z, input wire d0, input wire d1, input wire md
);
  reg init = 1'b1; always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin
    if (init) a_init_data: assume (ad == bd);                     // the two engines start from the same arbitrary data (cycle 0 only)
    e_data: assert (ad == bd);                                     // Stage 4.1 (docs/276 section 5): in EVERY cycle, reset included: these registers have no reset; asserted only outside reset, the step's hypothesis omitted them
    if (rst_n) begin
      e_out:    assert (ao == bo);
      e_scalar: assert (as == bs);
      e_job:    assert (aa == ba);
      e_row:    assert (ar == br);
      e_col:    assert (ac == bc);
      e_cell:   assert (al == bl);
      e_ref:    assert (ax == bx);
      e_tied:   assert (z == {NZ{1'b0}});
`ifdef S4_CANARY
      p_canary: assert (!d0);                                      // deliberately false: a job completes
`endif
      c_done:   cover (d0);                                        // (d0 && d1 is unreachable with one converter bank: found by the non-author review)
      c_split:  cover (md && d1);
    end
  end
endmodule
