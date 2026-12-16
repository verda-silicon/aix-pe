// PE-1.5d, group own: rtl/l1/l1_own.v alone, every input free. FORMAL ONLY. The properties are in the module's formal block (FORMAL_OWN).
// RESETS = 1: the L1's reset in any cycle (the table is cleared; the watched token survives if TKRESET = 1).
module own_ind #(parameter NP = 2, parameter R = 2, parameter GW = 2, parameter AW = 3, parameter CAPW = 6, parameter RQ = 2, parameter WQ = 2, parameter RESETS = 0, parameter TKALIAS = 0, parameter TKRESET = 0, parameter PR = 0, parameter RC = 0,
                 parameter XW = AW + 2, parameter RW = (R > 1) ? $clog2(R) : 1, parameter PW = (NP > 1) ? $clog2(NP) : 1) (input wire clk);
  (* anyseq *) reg rst_any;
  (* anyseq *) reg [NP-1:0] p_open, p_fldone, p_manage, rd_acc, rd_end, wr_acc, wr_end, rc_valid;
  (* anyseq *) reg [NP*RW-1:0] rd_ent, wr_ent, rc_ent; (* anyseq *) reg [NP*GW-1:0] rd_gen, wr_gen, rc_gen; (* anyseq *) reg [NP*XW-1:0] rd_lo, rd_hi, wr_lo, wr_hi;
  (* anyseq *) reg [NP*2-1:0] rc_op; (* anyseq *) reg [NP*(AW+1)-1:0] rc_lo, rc_hi; (* anyseq *) reg [NP*PW-1:0] rc_wr; (* anyseq *) reg [NP*NP-1:0] rc_rdm;
  wire [NP*2*XW-1:0] rd_key, wr_key; genvar gk;      // the key of a request: here its range itself (any function of which the range is a function will do)
  generate for (gk = 0; gk < NP; gk = gk + 1) begin : g_k assign rd_key[gk*2*XW +: 2*XW] = {rd_hi[gk*XW +: XW], rd_lo[gk*XW +: XW]}; assign wr_key[gk*2*XW +: 2*XW] = {wr_hi[gk*XW +: XW], wr_lo[gk*XW +: XW]}; end endgenerate
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init && !(RESETS != 0 && rst_any);
  wire [NP-1:0] rd_ok, wr_ok, rc_ready, rc_err, rd_vld, wr_vld, wr_hold, rc_rvalid; wire [NP*4-1:0] rd_code, wr_code, rc_code; wire [NP*2-1:0] rc_state; wire [NP*GW-1:0] rc_gout; wire [R*2-1:0] o_state; wire [R*GW-1:0] o_gen; wire [RW:0] o_used;
  l1_own #(.NP(NP), .R(R), .GW(GW), .AW(AW), .CAPW(CAPW), .RQ(RQ), .WQ(WQ), .XW(XW), .TKALIAS(TKALIAS), .TKRESET(TKRESET), .PR(PR), .RC(RC)) dut (.rd_key(rd_key), .wr_key(wr_key), .rd_vld(rd_vld), .wr_vld(wr_vld), .wr_hold(wr_hold), .rc_rvalid(rc_rvalid), .clk(clk), .rst_n(rst_n), .p_open(p_open), .p_fldone(p_fldone), .p_manage(p_manage),
    .rd_ent(rd_ent), .rd_gen(rd_gen), .rd_lo(rd_lo), .rd_hi(rd_hi), .rd_ok(rd_ok), .rd_code(rd_code), .rd_acc(rd_acc), .rd_end(rd_end),
    .wr_ent(wr_ent), .wr_gen(wr_gen), .wr_lo(wr_lo), .wr_hi(wr_hi), .wr_ok(wr_ok), .wr_code(wr_code), .wr_acc(wr_acc), .wr_end(wr_end),
    .rc_valid(rc_valid), .rc_ready(rc_ready), .rc_op(rc_op), .rc_ent(rc_ent), .rc_lo(rc_lo), .rc_hi(rc_hi), .rc_wr(rc_wr), .rc_rdm(rc_rdm), .rc_gen(rc_gen),
    .rc_err(rc_err), .rc_code(rc_code), .rc_state(rc_state), .rc_gout(rc_gout), .o_state(o_state), .o_gen(o_gen), .o_used(o_used));
endmodule
