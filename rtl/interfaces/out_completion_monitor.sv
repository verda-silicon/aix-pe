// Completion contract monitor of the DMA read-out side (docs/25_bidirectional_dma.md, rules CP1 to CP4 of contract version 2 for direction 1).
// SIMULATION AND FORMAL ONLY. Watches descriptor acceptance (refused descriptors apart), the words leaving on the egress stream, the commit
// acknowledgments of the destination and the completion pulse.
//   CP1  a descriptor completes in the cycle in which the acknowledgment of its last destination commit arrives: never without that
//        acknowledgment (same identifier, current epoch), never before all its words have left on the egress stream, and never later;
//   CP2  no word leaves on the egress stream that no accepted descriptor names;
//   CP3  completions are in the order of acceptance, one per descriptor (the identifier of a completion is the oldest outstanding one);
//   CP4  no more than QD descriptors are outstanding.
module out_completion_monitor #(parameter LW = 16, parameter IDW = 8, parameter EPW = 2, parameter CW = 3, parameter QD = 8) (
  input wire clk, input wire rst_n,
  input wire t_valid, input wire t_ready, input wire t_err, input wire [LW-1:0] t_words, input wire [IDW-1:0] t_id,
  input wire [CW-1:0] e_take,
  input wire k_valid, input wire [IDW-1:0] k_id, input wire [EPW-1:0] k_epoch, input wire [EPW-1:0] cfg_epoch,
  input wire d_valid, input wire [IDW-1:0] d_id,
  output reg [15:0] viol, output reg [31:0] accepted, output reg [31:0] completed, output reg [31:0] words
);
  localparam QW = $clog2(QD + 1);
  reg [IDW-1:0] qi [0:QD-1]; reg [31:0] qe [0:QD-1]; reg [QW-1:0] qn; reg [31:0] tot;      // outstanding descriptors, oldest first: identifier, stream position of the end; words accepted in all
  wire acc = t_valid && t_ready && !t_err;
  wire have = (qn != 0);
  wire ack = have && k_valid && (k_id == qi[0]) && (k_epoch == cfg_epoch) && (words >= qe[0]);
  wire bad = (d_valid != ack) || (d_valid && d_id != qi[0]) || (words + {{(32-CW){1'b0}}, e_take} > tot) || (acc && qn == QD[QW-1:0]);
`ifdef FORMAL
  always @(posedge clk) if (rst_n) assert (!bad);
`endif
  integer k;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin qn <= {QW{1'b0}}; tot <= 32'd0; viol <= 16'd0; accepted <= 32'd0; completed <= 32'd0; words <= 32'd0; for (k = 0; k < QD; k = k + 1) begin qi[k] <= {IDW{1'b0}}; qe[k] <= 32'd0; end end
  else begin
    if (bad && viol != 16'hFFFF) viol <= viol + 16'd1;
    words <= words + {{(32-CW){1'b0}}, e_take};
    if (acc) begin accepted <= accepted + 32'd1; tot <= tot + {{(32-LW){1'b0}}, t_words}; end
    if (d_valid) completed <= completed + 32'd1;
    if (d_valid && have) begin
      for (k = 0; k + 1 < QD; k = k + 1) begin qi[k] <= qi[k+1]; qe[k] <= qe[k+1]; end
      if (acc) begin qi[qn - 1'b1] <= t_id; qe[qn - 1'b1] <= tot + {{(32-LW){1'b0}}, t_words}; end
      qn <= qn - 1'b1 + (acc ? 1'b1 : 1'b0);
    end else if (acc && qn < QD[QW-1:0]) begin qi[qn] <= t_id; qe[qn] <= tot + {{(32-LW){1'b0}}, t_words}; qn <= qn + 1'b1; end
  end
endmodule
