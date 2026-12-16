// One L1 SRAM bank (PE-1.4, docs/30): a synthesizable behavioural memory behind the interface a compiled macro would have, so that a
// macro can replace this file. Nothing here says anything about timing, area or a macro that exists.
//   DEPTH words of WB bytes. Registered read: `re` in cycle t, data on `rdata` in cycle t + RLAT (RLAT = 1 to 4; 3 and 4 since PE-1.5 stage f.2, AC-74:
//   two more output registers; 1 and 2 are unchanged).
//   Write with a mask of WB / MASKG bits (one bit per MASKG bytes). The contents are not reset.
//   TP = 0: one port (1RW): one access per cycle, read or write; the user never raises `re` and `we` together (l1_xbar, check F7).
//   TP = 1: one read port and one write port (1R1W), both usable in one cycle. A read of the word that is written in the same cycle
//           returns the old word; the contract does not let a client depend on it (docs/15, MO1).
module l1_bank #(parameter DEPTH = 64, parameter AW = 6, parameter WB = 8, parameter MASKG = 1, parameter RLAT = 1, parameter TP = 1) (
  input  wire clk,
  input  wire re, input wire [AW-1:0] raddr, output wire [WB*8-1:0] rdata,
  input  wire we, input wire [AW-1:0] waddr, input wire [WB*8-1:0] wdata, input wire [WB/MASKG-1:0] wmask
);
  reg [WB*8-1:0] mem [0:DEPTH-1];
  reg [WB*8-1:0] wm, q1, q2, q3, q4;
  integer i;
  always @* for (i = 0; i < WB; i = i + 1) wm[i*8 +: 8] = {8{wmask[i / MASKG]}};
  wire [AW-1:0] a = (TP == 0 && we) ? waddr : raddr;          // a single-port macro has one address input
  always @(posedge clk) begin
    if (we) mem[waddr] <= (mem[waddr] & ~wm) | (wdata & wm);
    if (re) q1 <= mem[a];
    q2 <= q1; q3 <= q2; q4 <= q3;
  end
  assign rdata = (RLAT <= 1) ? q1 : (RLAT == 2) ? q2 : (RLAT == 3) ? q3 : q4;
endmodule
