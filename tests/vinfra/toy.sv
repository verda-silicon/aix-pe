// A toy for the SELF-TESTS of tools/vinfra.py (tests/unit/test_vinfra.py). Not a design of the project.
module toy (input wire clk, input wire rst_n, input wire en, output reg [3:0] q);
  always @(posedge clk or negedge rst_n) if (!rst_n) q <= 4'd0; else if (en && q != 4'd9) q <= q + 4'd1;
`ifdef TOY_FORMAL
  reg init = 1'b1;
  always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin
    a_reset: assume (rst_n == !init);
`ifdef TOY_EXTRA_ASSUME
    a_extra: assume (en || !en);
`endif
`ifdef TOY_VACUOUS
    a_never: assume (!en);                 // contradicts the cover below: a vacuous environment
`endif
    if (!init) begin
      p_bound: assert (q <= 4'd9);
`ifdef TOY_CANARY
      p_canary: assert (q != 4'd3);        // deliberately false: must be FOUND
`endif
      c_three: cover (q == 4'd3);
    end
  end
`endif
endmodule
