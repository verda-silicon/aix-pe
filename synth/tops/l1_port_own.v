// Synthesis top of PE-1.5 stage d (cost XD4): the ACCEPTANCE LOGIC of the L1 ports, without the channels and the banks: rtl/l1/l1_front.v in front of one
// rtl/l1/l1_guard.v per port. With CFGV = 0 and OWN = 0 it is the port guards of the tag alone (the reference); with them on it is the same plus validated
// configuration and the region table. Not part of any design: the request path from the client to the channel's valid is what is measured.
module l1_port_own #(parameter NP = 2, parameter WB = 64, parameter AW = 15, parameter CAPW = 32768, parameter RQ = 4, parameter WQ = 4, parameter NI = 4, parameter RLAT = 1,
                     parameter CFGV = 0, parameter OWN = 0, parameter R = 8, parameter GW = 4, parameter PR = 0, parameter RC = 0, parameter RB = 0,
                     parameter IW = $clog2(NI + 1), parameter RW = (R > 1) ? $clog2(R) : 1, parameter PW = (NP > 1) ? $clog2(NP) : 1, parameter TKW = RW + GW, parameter LBW = $clog2(WB + 1)) (
  input  wire clk, input wire rst_n,
  input  wire [NP-1:0] cfg_valid, input wire [NP*(AW+1)-1:0] cfg_wlo, input wire [NP*(AW+1)-1:0] cfg_whi, input wire [NP-1:0] cfg_manage, output wire [NP-1:0] cfg_ok, output wire [NP-1:0] cfg_err,
  input  wire [NP-1:0] fl_req, output wire [NP-1:0] fl_done, output wire [NP*2-1:0] p_epoch, output wire [NP*(AW+1)-1:0] a_wlo, output wire [NP*(AW+1)-1:0] a_whi,
  input  wire [NP-1:0] rq_valid, output wire [NP-1:0] rq_ready, output wire [NP-1:0] rq_err, output wire [NP*4-1:0] rq_code, input wire [NP*32-1:0] rq_addr, input wire [NP*16-1:0] rq_words, input wire [NP*LBW-1:0] rq_last, input wire [NP*TKW-1:0] rq_tok,
  input  wire [NP-1:0] wq_valid, output wire [NP-1:0] wq_ready, output wire [NP-1:0] wq_err, output wire [NP*4-1:0] wq_code, input wire [NP*32-1:0] wq_addr, input wire [NP*16-1:0] wq_words, input wire [NP*LBW-1:0] wq_last, input wire [NP*TKW-1:0] wq_tok,
  input  wire [NP*8-1:0] wq_id, input wire [NP*2-1:0] wq_epoch,
  output wire [NP-1:0] c_rq_valid, input wire [NP-1:0] c_rq_ready, output wire [NP-1:0] c_wq_valid, input wire [NP-1:0] c_wq_ready, input wire [NP-1:0] k_valid, input wire [NP*IW-1:0] ig_count, input wire [NP*IW-1:0] ig_take,
  input  wire [NP-1:0] rc_valid, output wire [NP-1:0] rc_ready, input wire [NP*2-1:0] rc_op, input wire [NP*RW-1:0] rc_ent, input wire [NP*(AW+1)-1:0] rc_lo, input wire [NP*(AW+1)-1:0] rc_hi,
  input  wire [NP*PW-1:0] rc_wr, input wire [NP*NP-1:0] rc_rdm, input wire [NP*GW-1:0] rc_gen, output wire [NP-1:0] rc_err, output wire [NP*4-1:0] rc_code, output wire [NP*2-1:0] rc_state, output wire [NP*GW-1:0] rc_gout,
  output wire [NP-1:0] o_open, output wire st_ovf, output wire [NP-1:0] rc_rvalid
);
  wire [NP-1:0] f_fl_req, f_rq_valid, f_wq_valid, g_rq_err, g_wq_err, flush, st_refused, g_rq_ready, g_wq_ready; wire [NP*(AW+1)-1:0] f_wlo, f_whi; wire [NP*3-1:0] g_rq_code, g_wq_code;
  wire [NP*32-1:0] g_rq_addr, g_wq_addr; wire [NP*16-1:0] g_rq_words, g_wq_words;
  l1_front #(.NP(NP), .WB(WB), .AW(AW), .CAPW(CAPW), .RQ(RQ), .WQ(WQ), .NI(NI), .CFGV(CFGV), .OWN(OWN), .R(R), .GW(GW), .PR(PR), .RC(RC), .RB(RB)) u_f (.g_rq_addr(g_rq_addr), .g_rq_words(g_rq_words), .g_wq_addr(g_wq_addr), .g_wq_words(g_wq_words), .rq_ready(rq_ready), .wq_ready(wq_ready), .rc_rvalid(rc_rvalid),.clk(clk), .rst_n(rst_n),
    .cfg_valid(cfg_valid), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi), .cfg_manage(cfg_manage), .cfg_ok(cfg_ok), .cfg_err(cfg_err), .fl_req(fl_req), .i_fl_req(f_fl_req), .i_cfg_wlo(f_wlo), .i_cfg_whi(f_whi), .a_wlo(a_wlo), .a_whi(a_whi),
    .rq_valid(rq_valid), .rq_addr(rq_addr), .rq_words(rq_words), .rq_tok(rq_tok), .rq_err(rq_err), .rq_code(rq_code), .wq_valid(wq_valid), .wq_addr(wq_addr), .wq_words(wq_words), .wq_tok(wq_tok), .wq_err(wq_err), .wq_code(wq_code),
    .i_rq_valid(f_rq_valid), .i_rq_ready(g_rq_ready), .i_rq_err(g_rq_err), .i_rq_code(g_rq_code), .i_wq_valid(f_wq_valid), .i_wq_ready(g_wq_ready), .i_wq_err(g_wq_err), .i_wq_code(g_wq_code),
    .o_open(o_open), .fl_done(fl_done), .k_valid(k_valid), .ig_count(ig_count), .ig_take(ig_take),
    .rc_valid(rc_valid), .rc_ready(rc_ready), .rc_op(rc_op), .rc_ent(rc_ent), .rc_lo(rc_lo), .rc_hi(rc_hi), .rc_wr(rc_wr), .rc_rdm(rc_rdm), .rc_gen(rc_gen), .rc_err(rc_err), .rc_code(rc_code), .rc_state(rc_state), .rc_gout(rc_gout),
    .o_state(), .o_gen(), .o_used(), .st_ovf(st_ovf));
  genvar gp;
  generate for (gp = 0; gp < NP; gp = gp + 1) begin : g_p
    l1_guard #(.WB(WB), .AW(AW), .CAPW(CAPW), .MASKG(1), .RLAT(RLAT), .WQ(WQ), .EPW(2)) u_g (.clk(clk), .rst_n(rst_n), .fl_req(f_fl_req[gp]), .fl_done(fl_done[gp]), .p_epoch(p_epoch[gp*2 +: 2]),
      .cfg_wlo(f_wlo[gp*(AW+1) +: AW+1]), .cfg_whi(f_whi[gp*(AW+1) +: AW+1]),
      .rq_valid(f_rq_valid[gp]), .rq_ready(g_rq_ready[gp]), .rq_err(g_rq_err[gp]), .rq_code(g_rq_code[gp*3 +: 3]), .rq_addr(g_rq_addr[gp*32 +: 32]), .rq_words(g_rq_words[gp*16 +: 16]), .rq_last(rq_last[gp*LBW +: LBW]),
      .wq_valid(f_wq_valid[gp]), .wq_ready(g_wq_ready[gp]), .wq_err(g_wq_err[gp]), .wq_code(g_wq_code[gp*3 +: 3]), .wq_addr(g_wq_addr[gp*32 +: 32]), .wq_words(g_wq_words[gp*16 +: 16]), .wq_last(wq_last[gp*LBW +: LBW]),
      .wq_id(wq_id[gp*8 +: 8]), .wq_epoch(wq_epoch[gp*2 +: 2]), .c_rq_valid(c_rq_valid[gp]), .c_rq_ready(c_rq_ready[gp]), .c_wq_valid(c_wq_valid[gp]), .c_wq_ready(c_wq_ready[gp]), .k_valid(k_valid[gp]),
      .flush(flush[gp]), .o_open(o_open[gp]), .o_wlo(), .o_whi(), .st_refused(st_refused[gp]));
  end endgenerate
endmodule
