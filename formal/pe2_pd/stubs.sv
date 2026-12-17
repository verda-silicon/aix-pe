// PE-2 proof decomposition (docs/163): the CONTROL ABSTRACTION of the engine. These two modules REPLACE rtl/matrix/mx_cell.v and rtl/matrix/win2f32.v in the
// model; rtl/matrix/mx_stream.v is the unmodified pinned file. Verification harness: no functional RTL.
// mx_cell: valid / first pipeline kept (cell_ctl.vh), all data free. win2f32: output free. Whatever the real modules compute is one of the behaviours of these.
module mx_cell #(parameter W = 48, parameter S = 24) (
  input  wire clk, input wire rst_n, input wire en,
  input  wire [18:0] a_in, input wire [18:0] b_in, input wire v_in, input wire first_in,
  output wire [18:0] a_q, output wire [18:0] b_q, output wire v_q, output wire first_q,
  output wire signed [W-1:0] acc, output wire f_nan, output wire f_pinf, output wire f_ninf
);
`include "formal/pe2_pd/cell_ctl.vh"
endmodule
module win2f32 #(parameter W = 48) (input wire signed [W-1:0] acc, input wire signed [10:0] ebase, input wire f_nan, input wire f_pinf, input wire f_ninf, output wire [31:0] y);
  assign y = $anyseq;
endmodule
