// One L0 SRAM bank (phase 5.2.3, docs/53): a synthesizable behavioural memory behind the interface a compiled macro
// would have, so that a macro can replace this file. Nothing here says anything about timing or area.
//   WB bytes per word, DEPTH words. Registered read: `re` in cycle t, data on `rdata` in cycle t + RLAT (RLAT = 1 or 2).
//   Write with a mask of WB / MASKG bits (one bit per MASKG bytes).
//   TP = 1: one read port and one write port (1R1W), both usable in the same cycle.
//   TP = 0: single port: one access per cycle, read or write (the user must not raise `re` and `we` together).
//   RDW: what a read returns when the same word is written in the same cycle (1R1W only): 0 the old word, 1 the new word.
module l0_bank #(parameter DEPTH = 64, parameter AW = 6, parameter WB = 8, parameter MASKG = 1, parameter RLAT = 1,
                 parameter TP = 1, parameter RDW = 0) (
  input  wire clk,
  input  wire re, input wire [AW-1:0] raddr, output wire [WB*8-1:0] rdata,
  input  wire we, input wire [AW-1:0] waddr, input wire [WB*8-1:0] wdata, input wire [WB/MASKG-1:0] wmask
);
  reg [WB*8-1:0] mem [0:DEPTH-1];
  reg [WB*8-1:0] wm, q1, q2;
  integer i;
  always @* for (i = 0; i < WB; i = i + 1) wm[i*8 +: 8] = {8{wmask[i / MASKG]}};
  wire [AW-1:0] a = (TP == 0 && we) ? waddr : raddr;          // a single-port macro has one address input
  wire [WB*8-1:0] merged = (mem[waddr] & ~wm) | (wdata & wm);
  always @(posedge clk) begin
    if (we) mem[waddr] <= merged;
    if (re) q1 <= (RDW != 0 && TP != 0 && we && waddr == raddr) ? merged : mem[a];
    q2 <= q1;
  end
  assign rdata = (RLAT <= 1) ? q1 : q2;
endmodule
