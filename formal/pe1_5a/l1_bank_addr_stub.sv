// PE-1.5a, FA10. FORMAL ONLY: a stand-in for rtl/l1/l1_bank.v (same name, parameters and ports) that stores nothing and reports HOW IT WAS ADDRESSED.
// It is used only by formal/pe1_5a/amap_fv.sv, whose subject is the address decode of rtl/l1/l1_xbar.v (unchanged); the bank itself is not the subject there.
//   read:  the response is {1, raddr} of the access RLAT cycles ago, or 0 if the bank was not read then (so a response taken from a bank that was not read
//          is seen by the harness)
//   write: the harness puts the row it expects into the low bits of the data of every write lane; a write whose row address differs from them fails here
module l1_bank #(parameter DEPTH = 64, parameter AW = 6, parameter WB = 8, parameter MASKG = 1, parameter RLAT = 1, parameter TP = 1) (
  input  wire clk,
  input  wire re, input wire [AW-1:0] raddr, output wire [WB*8-1:0] rdata,
  input  wire we, input wire [AW-1:0] waddr, input wire [WB*8-1:0] wdata, input wire [WB/MASKG-1:0] wmask
);
  reg [WB*8-1:0] q1, q2;
  always @(posedge clk) begin q1 <= re ? {{(WB*8-AW-1){1'b0}}, 1'b1, raddr} : {(WB*8){1'b0}}; q2 <= q1; end
  assign rdata = (RLAT <= 1) ? q1 : q2;
  always @* begin
    if (we) assert (waddr == wdata[AW-1:0]);      // the row the bank is written at is the row the harness computed for the lane's word address
    if (we) assert (&wmask);                       // and the write is the harness's (it always writes with a full mask)
    if (TP == 0) assert (!(re && we));
  end
endmodule
