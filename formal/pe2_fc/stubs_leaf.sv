// PE-2 final targeted formal activity (docs/171), check XC: INTERCONNECT model of the engine. These two modules REPLACE rtl/matrix/mx_cell.v and rtl/matrix/win2f32.v;
// rtl/matrix/mx_stream.v is the unmodified pinned file. Every OUTPUT of a cell and of a converter is a named free value (a LEAF: "whatever this instance produces");
// every INPUT is kept as a named net (a SINK: "what this instance receives"). Nothing is computed. Verification harness: no functional RTL.
module mx_cell #(parameter W = 48, parameter S = 24) (
  input  wire clk, input wire rst_n, input wire en,
  input  wire [18:0] a_in, input wire [18:0] b_in, input wire v_in, input wire first_in,
  output wire [18:0] a_q, output wire [18:0] b_q, output wire v_q, output wire first_q,
  output wire signed [W-1:0] acc, output wire f_nan, output wire f_pinf, output wire f_ninf
);
  (* keep *) wire [18:0] a_l = $anyseq; (* keep *) wire [18:0] b_l = $anyseq; (* keep *) wire v_l = $anyseq; (* keep *) wire f_l = $anyseq;
  (* keep *) wire [W-1:0] acc_l = $anyseq; (* keep *) wire [2:0] fl_l = $anyseq;
  assign a_q = a_l; assign b_q = b_l; assign v_q = v_l; assign first_q = f_l; assign acc = acc_l; assign {f_nan, f_pinf, f_ninf} = fl_l;
  (* keep *) wire [18:0] a_s = a_in; (* keep *) wire [18:0] b_s = b_in; (* keep *) wire v_s = v_in; (* keep *) wire f_s = first_in; (* keep *) wire en_s = en; (* keep *) wire rst_s = rst_n;
endmodule
module win2f32 #(parameter W = 48) (input wire signed [W-1:0] acc, input wire signed [10:0] ebase, input wire f_nan, input wire f_pinf, input wire f_ninf, output wire [31:0] y);
  (* keep *) wire [31:0] y_l = $anyseq;
  assign y = y_l;
  (* keep *) wire [W-1:0] acc_s = acc; (* keep *) wire [10:0] ebase_s = ebase; (* keep *) wire [2:0] fl_s = {f_nan, f_pinf, f_ninf};
endmodule
