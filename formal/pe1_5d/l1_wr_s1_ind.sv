// PE-1.5 stage f.2 (docs/81 section 6): the harness of formal/pe1_4 for this channel, with the flush free; the lane-ownership lemma is in the module's formal block.
// Formal wrapper of rtl/l1/l1_wr.v for the inductive check of its counting invariant (PE-1.4, requirements F3 to F5). FORMAL ONLY.
// Everything is free: write requests (any address, any length up to 65,535 words, any last-byte count, identifier, epoch), the stream (any
// number of offered words), the grants (any subset of the lanes that hold a word), the runtime limits. The assertions are inside l1_wr.v.
module l1_wr_s1_ind #(parameter WB = 1, parameter NO = 2, parameter NLW = 2, parameter WQ = 2, parameter WF = 4, parameter AW = 3, parameter MASKG = 1) (input wire clk);
  localparam OW = $clog2(NO + 1), LBW = $clog2(WB + 1), MKW = WB / MASKG, FWW = (NLW > 1) ? $clog2(NLW) : 1, FPW = (WF > 1) ? $clog2(WF) : 1;
  (* anyseq *) reg rst_any; (* anyseq *) reg wq_valid; (* anyseq *) reg [31:0] wq_addr; (* anyseq *) reg [15:0] wq_words; (* anyseq *) reg [LBW-1:0] wq_last; (* anyseq *) reg [7:0] wq_id; (* anyseq *) reg [1:0] wq_epoch;
  (* anyseq *) reg [OW-1:0] eg_count; (* anyseq *) reg [NO*WB*8-1:0] eg_data; (* anyseq *) reg [NLW-1:0] g_a; (* anyseq *) reg [OW-1:0] cfg_ew; (* anyseq *) reg [7:0] cfg_wmax;
  (* anyseq *) reg fl_any;      // (stage f.2) the port's flush in any cycle
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init && !rst_any;
  wire wq_ready, k_valid, es_fifo, es_nohdr, o_warb, st_illegal; wire [OW-1:0] eg_take; wire [7:0] k_id, o_wout; wire [1:0] k_epoch; wire [NLW-1:0] lw_valid; wire [NLW*AW-1:0] lw_addr; wire [NLW*WB*8-1:0] lw_data;
  wire [NLW*MKW-1:0] lw_mask; wire [FWW-1:0] lw_first; wire [FPW:0] o_fifo;
  always @* assume (eg_count <= NO);
  l1_wr #(.WB(WB), .NO(NO), .NLW(NLW), .WQ(WQ), .WF(WF), .AW(AW), .MASKG(MASKG)) dut (.clk(clk), .rst_n(rst_n), .flush(fl_any), .cfg_ew(cfg_ew), .cfg_wmax(cfg_wmax), .wq_valid(wq_valid), .wq_ready(wq_ready), .wq_addr(wq_addr), .wq_words(wq_words),
    .wq_last(wq_last), .wq_id(wq_id), .wq_epoch(wq_epoch), .eg_count(eg_count), .eg_data(eg_data), .eg_take(eg_take), .k_valid(k_valid), .k_id(k_id), .k_epoch(k_epoch), .lw_valid(lw_valid), .lw_addr(lw_addr), .lw_data(lw_data),
    .lw_mask(lw_mask), .lw_first(lw_first), .lw_grant(g_a & lw_valid), .o_wout(o_wout), .o_fifo(o_fifo), .es_fifo(es_fifo), .es_nohdr(es_nohdr), .o_warb(o_warb), .st_illegal(st_illegal));
  // what the invariant gives at the ports (F4): the level never exceeds the FIFO; never more words taken than offered or than the width
  always @* if (rst_n) begin assert (o_fifo <= WF); assert (eg_take <= eg_count && eg_take <= NO && eg_take <= cfg_ew); assert (o_wout <= WQ); end
endmodule
