// PE-1.5d, group cfg (FD8, FD17; invariant OI-8): rtl/l1/l1_cfg.v in front of rtl/l1/l1_guard.v (unchanged), every input free. FORMAL ONLY. INDUCTIVE.
//   C1  the window of an OPEN port is valid: lo <= hi <= capacity. So the guard never clips (VA-3 cannot apply)                    (OI-8)
//   C2  the active copy the PE's controllers read IS the guard's window while the port is open: the modules cannot disagree       (finding F-1)
//   C3  a port is open only with an accepted valid configuration                                                                (CF-5)
//   C4  an open port with the EMPTY window accepts nothing: no request reaches a channel                                         (CF-2)
// Used: K1, K3, K4 of l1_cfg (its formal block is on) and nothing of the guard beyond its text.
module cfg_guard_ind #(parameter AW = 3, parameter CAPW = 6, parameter RLAT = 1, parameter WQ = 2) (input wire clk);
  localparam WB = 1, LBW = 1;
  (* anyseq *) reg cfg_valid, cfg_manage, fl_req, rq_valid, wq_valid, c_rq_ready, c_wq_ready, k_valid; (* anyseq *) reg [AW:0] cfg_wlo, cfg_whi;
  (* anyseq *) reg [31:0] rq_addr, wq_addr; (* anyseq *) reg [15:0] rq_words, wq_words; (* anyseq *) reg [LBW-1:0] rq_last, wq_last; (* anyseq *) reg [7:0] wq_id; (* anyseq *) reg [1:0] wq_epoch;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init;
  wire cfg_ok, cfg_err, g_fl_req, a_manage, o_has, o_pm, fl_done, rq_ready, rq_err, wq_ready, wq_err, c_rq_valid, c_wq_valid, flush, o_open, st_refused; wire [AW:0] g_wlo, g_whi, a_wlo, a_whi, o_wlo, o_whi; wire [1:0] p_epoch; wire [2:0] rq_code, wq_code;
  l1_cfg #(.AW(AW), .CAPW(CAPW)) u_c (.clk(clk), .rst_n(rst_n), .cfg_valid(cfg_valid), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi), .cfg_manage(cfg_manage), .cfg_ok(cfg_ok), .cfg_err(cfg_err),
    .fl_req(fl_req), .g_open(o_open), .g_fl_req(g_fl_req), .g_wlo(g_wlo), .g_whi(g_whi), .a_manage(a_manage), .a_wlo(a_wlo), .a_whi(a_whi), .o_has(o_has), .o_pm(o_pm));
  l1_guard #(.WB(WB), .AW(AW), .CAPW(CAPW), .MASKG(1), .RLAT(RLAT), .WQ(WQ), .EPW(2)) u_g (.clk(clk), .rst_n(rst_n), .fl_req(g_fl_req), .fl_done(fl_done), .p_epoch(p_epoch), .cfg_wlo(g_wlo), .cfg_whi(g_whi),
    .rq_valid(rq_valid), .rq_ready(rq_ready), .rq_err(rq_err), .rq_code(rq_code), .rq_addr(rq_addr), .rq_words(rq_words), .rq_last(rq_last),
    .wq_valid(wq_valid), .wq_ready(wq_ready), .wq_err(wq_err), .wq_code(wq_code), .wq_addr(wq_addr), .wq_words(wq_words), .wq_last(wq_last), .wq_id(wq_id), .wq_epoch(wq_epoch),
    .c_rq_valid(c_rq_valid), .c_rq_ready(c_rq_ready), .c_wq_valid(c_wq_valid), .c_wq_ready(c_wq_ready), .k_valid(k_valid), .flush(flush), .o_open(o_open), .o_wlo(o_wlo), .o_whi(o_whi), .st_refused(st_refused));
  always @* if (rst_n) begin
    if (o_open) begin
      assert (o_wlo <= o_whi && {28'd0, o_whi} <= CAPW);                    // C1
      assert (o_wlo == a_wlo && o_whi == a_whi);                           // C2
      assert (o_has);                                                      // C3
      if (o_wlo == o_whi) assert (!c_rq_valid && !c_wq_valid);             // C4
    end
    cover (o_open && o_wlo == o_whi && rq_valid && rq_ready && rq_err && rq_code == 3'd4);      // the disabled port refuses with RANGE
    cover (o_open && o_wlo == 0 && {28'd0, o_whi} == CAPW && c_wq_valid && c_wq_ready);
    cover (o_open && cfg_err);                                                                  // an invalid update while the port is open
    cover (o_open && cfg_ok && (cfg_wlo != o_wlo || cfg_whi != o_whi));                         // a valid update of an open port: pending only
    cover (o_open && {28'd0, o_whi} == CAPW && o_wlo == CAPW);                                  // the empty window at the capacity, open
  end
endmodule
