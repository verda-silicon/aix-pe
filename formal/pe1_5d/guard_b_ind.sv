// Formal wrapper of rtl/dma/l0_dma_out_guard_b.v (PE-1.5d). FORMAL ONLY. Every input free; the invariant is stated inside the module (FORMAL_OGB).
module guard_b_ind #(parameter NB = 2, parameter WB = 2, parameter DEPTH = 4, parameter AWD = 3, parameter LW = 4, parameter MASKG = 1, parameter IDW = 2, parameter WAW = 3, parameter NT = 3, parameter RW = 1, parameter GW = 2, parameter RCM = 0)      // RCM = 1: the answer of the seal comes in any later cycle, or never (free) (input wire clk);
  localparam LBW = $clog2(WB + 1), TKW = RW + GW;
  (* anyseq *) reg rst_any; (* anyseq *) reg link_up; (* anyseq *) reg lkab; (* anyseq *) reg [WAW:0] cfg_wlo; (* anyseq *) reg [WAW:0] cfg_whi;
  (* anyseq *) reg g_valid; (* anyseq *) reg [AWD-1:0] g_base; (* anyseq *) reg [LW-1:0] g_words; (* anyseq *) reg [LBW-1:0] g_last; (* anyseq *) reg [3:0] g_glg; (* anyseq *) reg [7:0] g_g0; (* anyseq *) reg [31:0] g_l1; (* anyseq *) reg [IDW-1:0] g_id;
  (* anyseq *) reg [TKW-1:0] g_tok; (* anyseq *) reg g_seal, x_valid, rc_ready, rc_err, rc_rv_any; (* anyseq *) reg [IDW-1:0] x_id;
  (* anyseq *) reg t_ready; (* anyseq *) reg t_err; (* anyseq *) reg d_valid; (* anyseq *) reg [IDW-1:0] d_id; (* anyseq *) reg c_ready;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init && !rst_any;
  wire g_ready, g_err, t_valid, c_valid, st_mismatch, c_sealed, rc_valid; wire [2:0] g_code; wire [IDW-1:0] c_id; wire [1:0] c_status; wire [RW-1:0] rc_ent; wire [GW-1:0] rc_gen;
  l0_dma_out_guard_b #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .AWD(AWD), .LW(LW), .MASKG(MASKG), .IDW(IDW), .WAW(WAW), .NT(NT), .RW(RW), .GW(GW)) dut (.clk(clk), .rst_n(rst_n), .link_up(link_up), .lkab(lkab), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi),
    .g_valid(g_valid), .g_ready(g_ready), .g_err(g_err), .g_code(g_code), .g_base(g_base), .g_words(g_words), .g_last(g_last), .g_glg(g_glg), .g_g0(g_g0), .g_l1(g_l1), .g_id(g_id), .g_tok(g_tok), .g_seal(g_seal),
    .t_valid(t_valid), .t_ready(t_ready), .t_err(t_err), .d_valid(d_valid), .d_id(d_id), .x_valid(x_valid), .x_id(x_id), .c_valid(c_valid), .c_ready(c_ready), .c_id(c_id), .c_status(c_status), .c_sealed(c_sealed),
    .rc_valid(rc_valid), .rc_ready(rc_ready && rc_valid), .rc_rvalid((RCM != 0) ? rc_rv_any : (rc_ready && rc_valid)), .rc_err(rc_err), .rc_ent(rc_ent), .rc_gen(rc_gen), .o_out(), .st_mismatch(st_mismatch));
endmodule
