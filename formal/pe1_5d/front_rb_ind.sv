// PE-1.5 stage f, group rb: rtl/l1/l1_front.v alone with the registered request boundary; the guard's answers, the clients, the port state and the control
// channel free. FORMAL ONLY. The properties are in the front's formal block (FORMAL_RB). The guard is only required to answer as a guard does at its
// interface: no error without a handshake of its own.
module front_rb_ind #(parameter NP = 2, parameter OWN = 1, parameter RC = 0, parameter R = 2, parameter GW = 2, parameter AW = 3, parameter CAPW = 6, parameter RQ = 2, parameter WQ = 2, parameter WB = 1, parameter NI = 1,
                      parameter RW = (R > 1) ? $clog2(R) : 1, parameter PW = (NP > 1) ? $clog2(NP) : 1, parameter TKW = RW + GW, parameter IW = $clog2(NI + 1)) (input wire clk);
  (* anyseq *) reg [NP-1:0] cfg_valid, cfg_manage, fl_req, rq_valid, wq_valid, i_rq_ready, i_rq_err, i_wq_ready, i_wq_err, o_open, fl_done, k_valid, rc_valid;
  (* anyseq *) reg [NP*(AW+1)-1:0] cfg_wlo, cfg_whi, rc_lo, rc_hi; (* anyseq *) reg [NP*32-1:0] rq_addr, wq_addr; (* anyseq *) reg [NP*16-1:0] rq_words, wq_words; (* anyseq *) reg [NP*TKW-1:0] rq_tok, wq_tok;
  (* anyseq *) reg [NP*3-1:0] i_rq_code, i_wq_code; (* anyseq *) reg [NP*IW-1:0] ig_count, ig_take; (* anyseq *) reg [NP*2-1:0] rc_op; (* anyseq *) reg [NP*RW-1:0] rc_ent; (* anyseq *) reg [NP*PW-1:0] rc_wr;
  (* anyseq *) reg [NP*NP-1:0] rc_rdm; (* anyseq *) reg [NP*GW-1:0] rc_gen;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0; wire rst_n = !f_init;
  wire [NP-1:0] i_rq_valid, i_wq_valid, rq_err, wq_err, rq_ready, wq_ready;
  l1_front #(.NP(NP), .WB(WB), .AW(AW), .CAPW(CAPW), .RQ(RQ), .WQ(WQ), .NI(NI), .CFGV(1), .OWN(OWN), .R(R), .GW(GW), .PR(0), .RC(RC), .RB(1)) dut (.clk(clk), .rst_n(rst_n),
    .cfg_valid(cfg_valid), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi), .cfg_manage(cfg_manage), .fl_req(fl_req), .rq_valid(rq_valid), .rq_addr(rq_addr), .rq_words(rq_words), .rq_tok(rq_tok), .rq_err(rq_err),
    .wq_valid(wq_valid), .wq_addr(wq_addr), .wq_words(wq_words), .wq_tok(wq_tok), .wq_err(wq_err), .rq_ready(rq_ready), .wq_ready(wq_ready),
    .i_rq_valid(i_rq_valid), .i_rq_ready(i_rq_ready), .i_rq_err(i_rq_err), .i_rq_code(i_rq_code), .i_wq_valid(i_wq_valid), .i_wq_ready(i_wq_ready), .i_wq_err(i_wq_err), .i_wq_code(i_wq_code),
    .o_open(o_open), .fl_done(fl_done), .k_valid(k_valid), .ig_count(ig_count), .ig_take(ig_take),
    .rc_valid(rc_valid), .rc_op(rc_op), .rc_ent(rc_ent), .rc_lo(rc_lo), .rc_hi(rc_hi), .rc_wr(rc_wr), .rc_rdm(rc_rdm), .rc_gen(rc_gen));
  // the guard's interface (docs/39): an error is reported only with its own handshake, and then with a code; no code means no error
  genvar g; generate for (g = 0; g < NP; g = g + 1) begin : g_a
    always @(*) begin
      assume (i_rq_err[g] == (i_rq_valid[g] && i_rq_ready[g] && i_rq_code[g*3 +: 3] != 3'd0));
      assume (i_wq_err[g] == (i_wq_valid[g] && i_wq_ready[g] && i_wq_code[g*3 +: 3] != 3'd0));
    end
  end endgenerate
endmodule
