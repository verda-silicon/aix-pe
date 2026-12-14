// BEHAVIOURAL MODEL - NOT HARDWARE. The client side of the flush handshake of one L1 port (port contract version 2, docs/39, clause FL-6) for a
// simulation client that does not have it: fl_req from the L1's reset until fl_done has been seen. Used for the behavioural traffic source
// sim/models/l1_sys_traffic.sv on port 1 (a PROXY), which is a version 1 client. Nothing in this file is synthesized.
module l1_client_open (input wire clk, input wire rst_n, input wire fl_done, output reg fl_req);
  always @(posedge clk or negedge rst_n) if (!rst_n) fl_req <= 1'b1; else if (fl_done) fl_req <= 1'b0;
endmodule
