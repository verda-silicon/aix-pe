// Descriptor completion contract monitor of the DMA write side (docs/16_dma_descriptor_and_completion.md, rule CP). SIMULATION AND FORMAL ONLY.
// Watches descriptor acceptance (t_valid && t_ready, with the number of words), the write lanes (a word is COMMITTED in the cycle its lane
// is granted by its bank) and the completion pulse.
//   CP1  completion is signalled in the cycle in which the last word of the oldest outstanding descriptor is committed: never earlier
//        (not when the last word enters a buffer or a lane register), never later, never without an outstanding descriptor;
//   CP2  no word is committed without an outstanding descriptor, and never more words than the descriptors accepted so far name;
//   CP3  descriptors complete in the order they were accepted, one at a time (the monitor's queue is that order);
//   CP4  no more than DQ + 1 descriptors are outstanding (DQ queued and one in progress).
module completion_monitor #(parameter NWL = 4, parameter LW = 16, parameter DQ = 2, parameter QD = 4) (
  input wire clk, input wire rst_n,
  input wire t_valid, input wire t_ready, input wire [LW-1:0] t_words,
  input wire [NWL-1:0] w_valid, input wire [NWL-1:0] w_grant, input wire done,
  output reg [15:0] viol, output reg [31:0] accepted, output reg [31:0] completed, output reg [31:0] committed_words
);
  localparam QW = $clog2(QD + 1);
  reg [LW-1:0] q [0:QD-1]; reg [QW-1:0] qn; reg [LW-1:0] left;      // q[0 .. qn-1]: words of the outstanding descriptors, oldest first; left: words of the oldest not yet committed
  reg [LW-1:0] g; integer l, k;
  always @* begin g = {LW{1'b0}}; for (l = 0; l < NWL; l = l + 1) if (w_valid[l] && w_grant[l]) g = g + 1'b1; end
  wire acc = t_valid && t_ready;
  wire have = (qn != 0);
  wire last = have && (g == left) && (g != 0);
  wire bad = (done != last) || (!have && g != 0) || (have && g > left) || (acc && qn == QD[QW-1:0]) || (qn > (DQ + 1));
`ifdef FORMAL
  always @(posedge clk) if (rst_n) assert (!bad);
`endif
  always @(posedge clk or negedge rst_n) if (!rst_n) begin qn <= {QW{1'b0}}; left <= {LW{1'b0}}; viol <= 16'd0; accepted <= 32'd0; completed <= 32'd0; committed_words <= 32'd0; for (k = 0; k < QD; k = k + 1) q[k] <= {LW{1'b0}}; end
  else begin
    if (bad && viol != 16'hFFFF) viol <= viol + 16'd1;
    committed_words <= committed_words + {{(32-LW){1'b0}}, g};
    if (acc) accepted <= accepted + 32'd1;
    if (done) completed <= completed + 32'd1;
    // the queue: a completion removes the oldest, an acceptance appends
    if (last) begin
      for (k = 0; k + 1 < QD; k = k + 1) q[k] <= q[k+1];
      left <= (qn > 1) ? q[1] : (acc ? t_words : {LW{1'b0}});
      if (acc && qn >= 1) q[qn - 1'b1] <= t_words;
      qn <= qn - 1'b1 + (acc ? 1'b1 : 1'b0);
    end else begin
      if (have) left <= left - g;
      if (acc && qn < QD[QW-1:0]) begin q[qn] <= t_words; qn <= qn + 1'b1; if (!have) left <= t_words; end
    end
  end
endmodule
