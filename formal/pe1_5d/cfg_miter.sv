// PE-1.5d, group cfg (FD21, clauses CF-3, CF-7): an invalid configuration update changes nothing. FORMAL ONLY.
// Two copies of the same logic with the same inputs; copy B is given, in addition, INVALID updates in any cycle in which copy A has no update.
//   GUARD = 0   rtl/l1/l1_cfg.v alone. Every register of the module is an output, so equality of the outputs is equality of the state: INDUCTIVE.
//               Everything else of the L1 and of the PE sees the configuration only through these outputs, so nothing else can differ either.
//   GUARD = 1   the same with rtl/l1/l1_guard.v behind each copy and free traffic (requests, channel readies, acknowledgments, flushes): every output of
//               the guard, in every cycle, equal in the two copies. BOUNDED (the guard's registers are not outputs).
module cfg_miter #(parameter AW = 3, parameter CAPW = 6, parameter GUARD = 0, parameter RLAT = 1, parameter WQ = 2) (input wire clk);
  (* anyseq *) reg a_valid, cfg_manage, fl_req, x_valid, x_manage, g_open_any; (* anyseq *) reg [AW:0] cfg_wlo, cfg_whi, x_wlo, x_whi;
  (* anyseq *) reg rq_valid, wq_valid, c_rq_ready, c_wq_ready, k_valid; (* anyseq *) reg [31:0] rq_addr, wq_addr; (* anyseq *) reg [15:0] rq_words, wq_words; (* anyseq *) reg rq_last, wq_last; (* anyseq *) reg [7:0] wq_id; (* anyseq *) reg [1:0] wq_epoch;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init;
  wire x_inv = (x_wlo > x_whi) || ({28'd0, x_whi} > CAPW);
  wire extra = x_valid && !a_valid && x_inv;                                // the invalid update only copy B sees
  wire [1:0] ok, err, gfl, am, has, pm, open; wire [2*(AW+1)-1:0] gl, gh, al, ah;
  wire [1:0] fl_done, rq_ready, rq_err, wq_ready, wq_err, crv, cwv, flush, refused; wire [2*(AW+1)-1:0] ol, oh; wire [3:0] ep; wire [5:0] rqc, wqc;
  genvar g;
  generate for (g = 0; g < 2; g = g + 1) begin : c
    wire v = (g == 1 && extra) ? 1'b1 : a_valid;
    l1_cfg #(.AW(AW), .CAPW(CAPW)) u_c (.clk(clk), .rst_n(rst_n), .cfg_valid(v), .cfg_wlo((g == 1 && extra) ? x_wlo : cfg_wlo), .cfg_whi((g == 1 && extra) ? x_whi : cfg_whi), .cfg_manage((g == 1 && extra) ? x_manage : cfg_manage),
      .cfg_ok(ok[g]), .cfg_err(err[g]), .fl_req(fl_req), .g_open((GUARD != 0) ? open[g] : g_open_any), .g_fl_req(gfl[g]), .g_wlo(gl[g*(AW+1) +: AW+1]), .g_whi(gh[g*(AW+1) +: AW+1]),
      .a_manage(am[g]), .a_wlo(al[g*(AW+1) +: AW+1]), .a_whi(ah[g*(AW+1) +: AW+1]), .o_has(has[g]), .o_pm(pm[g]));
    if (GUARD != 0) begin : gd
      l1_guard #(.WB(1), .AW(AW), .CAPW(CAPW), .MASKG(1), .RLAT(RLAT), .WQ(WQ), .EPW(2)) u_g (.clk(clk), .rst_n(rst_n), .fl_req(gfl[g]), .fl_done(fl_done[g]), .p_epoch(ep[g*2 +: 2]), .cfg_wlo(gl[g*(AW+1) +: AW+1]), .cfg_whi(gh[g*(AW+1) +: AW+1]),
        .rq_valid(rq_valid), .rq_ready(rq_ready[g]), .rq_err(rq_err[g]), .rq_code(rqc[g*3 +: 3]), .rq_addr(rq_addr), .rq_words(rq_words), .rq_last(rq_last),
        .wq_valid(wq_valid), .wq_ready(wq_ready[g]), .wq_err(wq_err[g]), .wq_code(wqc[g*3 +: 3]), .wq_addr(wq_addr), .wq_words(wq_words), .wq_last(wq_last), .wq_id(wq_id), .wq_epoch(wq_epoch),
        .c_rq_valid(crv[g]), .c_rq_ready(c_rq_ready), .c_wq_valid(cwv[g]), .c_wq_ready(c_wq_ready), .k_valid(k_valid), .flush(flush[g]), .o_open(open[g]), .o_wlo(ol[g*(AW+1) +: AW+1]), .o_whi(oh[g*(AW+1) +: AW+1]), .st_refused(refused[g]));
    end else begin : ngd
      assign open[g] = g_open_any; assign fl_done[g] = 1'b0; assign rq_ready[g] = 1'b0; assign rq_err[g] = 1'b0; assign wq_ready[g] = 1'b0; assign wq_err[g] = 1'b0; assign crv[g] = 1'b0; assign cwv[g] = 1'b0; assign flush[g] = 1'b0; assign refused[g] = 1'b0;
      assign ol[g*(AW+1) +: AW+1] = 0; assign oh[g*(AW+1) +: AW+1] = 0; assign ep[g*2 +: 2] = 2'd0; assign rqc[g*3 +: 3] = 3'd0; assign wqc[g*3 +: 3] = 3'd0;
    end
  end endgenerate
  always @* if (rst_n) begin
    assert (gfl[0] == gfl[1] && gl[0 +: AW+1] == gl[AW+1 +: AW+1] && gh[0 +: AW+1] == gh[AW+1 +: AW+1] && am[0] == am[1] && al[0 +: AW+1] == al[AW+1 +: AW+1] && ah[0 +: AW+1] == ah[AW+1 +: AW+1] && has[0] == has[1] && pm[0] == pm[1]);
    assert (ok[0] == ok[1]);                                                 // the invalid update is not accepted
    assert (err[1] == (err[0] || extra));                                    // ... and it is answered with an error: the only difference
    if (GUARD != 0) begin
      assert (open[0] == open[1] && fl_done[0] == fl_done[1] && rq_ready[0] == rq_ready[1] && rq_err[0] == rq_err[1] && wq_ready[0] == wq_ready[1] && wq_err[0] == wq_err[1] && crv[0] == crv[1] && cwv[0] == cwv[1]);
      assert (flush[0] == flush[1] && refused[0] == refused[1] && ol[0 +: AW+1] == ol[AW+1 +: AW+1] && oh[0 +: AW+1] == oh[AW+1 +: AW+1] && ep[1:0] == ep[3:2] && rqc[2:0] == rqc[5:3] && wqc[2:0] == wqc[5:3]);
      cover (extra && open[1] && cwv[1] && c_wq_ready);                      // an invalid update in the cycle in which a write request is accepted
      cover (extra && flush[1] && !fl_done[1]);                              // ... during a flush
    end
    cover (extra && has[1]); cover (extra && !has[1]);
  end
endmodule
