// Ready / valid contract monitor (docs/15_memory_interface_contract.md, rule RV). SIMULATION AND FORMAL ONLY: never synthesized as hardware.
//   RV1  a transfer happens in a cycle in which valid and ready are both high at the clock edge, and only then;
//   RV2  valid, once high, stays high until the transfer (the producer may not withdraw an offer);
//   RV3  the payload is stable from the cycle valid rises until the transfer.
// The same monitor serves request / grant lanes (valid = request, ready = grant).
// Under FORMAL the rules are assertions (or, with ASSUME = 1, assumptions about an environment); in simulation violations are counted.
module rv_monitor #(parameter W = 8, parameter ASSUME = 0) (
  input wire clk, input wire rst_n, input wire valid, input wire ready, input wire [W-1:0] payload,
  output reg [15:0] viol, output reg [31:0] transfers
);
  reg pv, pr; reg [W-1:0] pp; reg init;
  wire held = init && pv && !pr;                 // an offer was pending at the last edge and was not taken
  wire bad_valid = held && !valid, bad_payload = held && valid && (payload != pp);
`ifdef FORMAL
  initial init = 1'b0;
  always @(posedge clk) begin
    if (!rst_n) init <= 1'b0; else begin init <= 1'b1; pv <= valid; pr <= ready; pp <= payload; end
    if (rst_n) begin
      if (ASSUME != 0) begin assume (!bad_valid); assume (!bad_payload); end
      else begin assert (!bad_valid); assert (!bad_payload); end
    end
  end
  always @* begin viol = 16'd0; transfers = 32'd0; end
`else
  always @(posedge clk or negedge rst_n) if (!rst_n) begin init <= 1'b0; pv <= 1'b0; pr <= 1'b0; pp <= {W{1'b0}}; viol <= 16'd0; transfers <= 32'd0; end
  else begin
    init <= 1'b1; pv <= valid; pr <= ready; pp <= payload;
    if ((bad_valid || bad_payload) && viol != 16'hFFFF) viol <= viol + 16'd1;
    if (valid && ready) transfers <= transfers + 32'd1;
  end
`endif
endmodule
