// Formal harness of the flush handshake (PE-1.4 closure, docs/39 section 2): the PE's link controller rtl/dma/dma_link.v against the port guard
// rtl/l1/l1_guard.v, each with a reset of its own that comes in any cycle (synchronous: clause RS-0), and link errors in any cycle. FORMAL ONLY.
//   H1  the link is up and not aborting only while the L1 is out of reset and the port is open (the controllers issue only then: clause FL-6)
//   H2  between any event after which something of the PE could still be in the L1 (a reset of the PE, a link abort) and the next time the link is up,
//       the port has been closed (HELD or CLOSED) or the L1 in reset: a state in which, by the guard's invariant and the channels' flush, nothing of the
//       port is in flight. So nothing of before can meet a transaction of after, whatever the identifiers and the epoch (section 2.2)
//   H3  forward progress of the handshake under ONE assumption, that neither side is reset and no link error is raised for T cycles: after T = RLAT + 5
//       such cycles (bounded check; with CHK3 = 0 the other three are checked alone, for the induction) the link is up and the port open. Nothing else is assumed: no service from any other port, no response taken by the client
//   H4  the client asks for a flush from the first cycle of its reset (clause FL-7), and never while the link is up
module link_fv #(parameter RLAT = 2, parameter T = RLAT + 5, parameter CHK3 = 1) (input wire clk);
  (* anyseq *) reg pe_rst_any; (* anyseq *) reg l1_rst_any; (* anyseq *) reg lk_err; (* anyseq *) reg c_rq_ready; (* anyseq *) reg c_wq_ready;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire pe_rst_n = !f_init && !pe_rst_any, l1_rst_n = !f_init && !l1_rst_any;
  wire fl_req, fl_done, link_up, lkab, lrst_n, st_lkerr, o_open, flush; wire [7:0] o_aborts; wire [1:0] p_epoch;
  dma_link lk (.clk(clk), .rst_n(pe_rst_n), .fl_done(fl_done), .lk_err(lk_err), .fl_req(fl_req), .link_up(link_up), .lkab(lkab), .lrst_n(lrst_n), .st_lkerr(st_lkerr), .o_aborts(o_aborts));
  l1_guard #(.WB(1), .AW(2), .CAPW(4), .MASKG(1), .RLAT(RLAT), .WQ(2)) g (.clk(clk), .rst_n(l1_rst_n), .fl_req(fl_req), .fl_done(fl_done), .p_epoch(p_epoch), .cfg_wlo(3'd0), .cfg_whi(3'd4),
    .rq_valid(1'b0), .rq_ready(), .rq_err(), .rq_code(), .rq_addr(32'd0), .rq_words(16'd0), .rq_last(1'b0), .wq_valid(1'b0), .wq_ready(), .wq_err(), .wq_code(), .wq_addr(32'd0), .wq_words(16'd0), .wq_last(1'b0),
    .wq_id(8'd0), .wq_epoch(2'd0), .c_rq_valid(), .c_rq_ready(c_rq_ready), .c_wq_valid(), .c_wq_ready(c_wq_ready), .k_valid(1'b0), .flush(flush), .o_open(o_open), .o_wlo(), .o_whi(), .st_refused());
  wire clean = !l1_rst_n || fl_done;                                    // the port is HELD or CLOSED, or the L1 is in reset: nothing of the port is in flight
  reg f_dirty; reg [7:0] f_q;
  always @(posedge clk) begin
    f_dirty <= (!pe_rst_n || lkab) ? !clean : (clean ? 1'b0 : f_dirty);
    f_q <= (!pe_rst_n || !l1_rst_n || lk_err || f_init) ? 8'd0 : (f_q == 8'hFF) ? 8'hFF : f_q + 8'd1;
  end
  initial begin f_dirty = 1'b1; f_q = 8'd0; end
  always @* if (!f_init) begin
    if (pe_rst_n && link_up && !lkab) assert (l1_rst_n && o_open);                                // H1
    if (pe_rst_n && link_up) assert (!f_dirty);                                                  // H2
    if (CHK3 != 0 && f_q >= T && pe_rst_n && l1_rst_n) assert (link_up && o_open);                           // H3 (a reset in this very cycle ends the quiet period)
    if (!pe_rst_n) assert (fl_req);                                                              // H4
    if (pe_rst_n && link_up) assert (!fl_req);
    // reachability: the link up; an abort because the L1 was reset; an abort because of a link error; the L1 reset while the client is still asking;
    // the client reset while the port is flushing; the link up again after an abort
    cover (pe_rst_n && link_up && o_open);
    cover (pe_rst_n && lkab && !l1_rst_n);
    cover (pe_rst_n && lkab && l1_rst_n && !fl_done);
    cover (pe_rst_n && fl_req && !l1_rst_n);
    cover (!pe_rst_n && l1_rst_n && !o_open && !fl_done);
    cover (pe_rst_n && link_up && o_aborts == 8'd2);
  end
endmodule
