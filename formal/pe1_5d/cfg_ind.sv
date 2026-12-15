// PE-1.5d, group cfg (FD8, FD17): rtl/l1/l1_cfg.v alone, every input free. FORMAL ONLY. K1 to K4 are in the module's formal block (FORMAL_CFG).
// Here, written again and independently of the module's text: WHAT a valid update is (docs/60 section 3, clauses CF-1, CF-2), with its six boundary cases.
module cfg_ind #(parameter AW = 3, parameter CAPW = 6) (input wire clk);
  (* anyseq *) reg cfg_valid, cfg_manage, fl_req, g_open; (* anyseq *) reg [AW:0] cfg_wlo, cfg_whi;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init;
  wire cfg_ok, cfg_err, g_fl_req, a_manage, o_has, o_pm; wire [AW:0] g_wlo, g_whi, a_wlo, a_whi;
  l1_cfg #(.AW(AW), .CAPW(CAPW)) dut (.clk(clk), .rst_n(rst_n), .cfg_valid(cfg_valid), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi), .cfg_manage(cfg_manage), .cfg_ok(cfg_ok), .cfg_err(cfg_err),
    .fl_req(fl_req), .g_open(g_open), .g_fl_req(g_fl_req), .g_wlo(g_wlo), .g_whi(g_whi), .a_manage(a_manage), .a_wlo(a_wlo), .a_whi(a_whi), .o_has(o_has), .o_pm(o_pm));
  wire valid = ({1'b0, cfg_wlo} <= {1'b0, cfg_whi}) && ({28'd0, cfg_whi} <= CAPW);
  always @* if (rst_n) begin
    assert (cfg_ok == (cfg_valid && valid) && cfg_err == (cfg_valid && !valid));
    // the six boundary cases
    if (cfg_valid && cfg_wlo == 0 && cfg_whi == CAPW) assert (cfg_ok);                           // 1 the whole capacity
    if (cfg_valid && cfg_wlo == cfg_whi && cfg_whi <= CAPW) assert (cfg_ok);                     // 2, 3 the empty window anywhere up to and AT the capacity: valid, disabled
    if (cfg_valid && cfg_whi == CAPW + 1) assert (cfg_err);                                      // 4, 5 one beyond the capacity, empty or not
    if (cfg_valid && cfg_wlo > cfg_whi) assert (cfg_err);                                        // 6 reversed
    if (o_has) assert (g_wlo <= g_whi && {28'd0, g_whi} <= CAPW);                                // what the guard can latch is always valid: its own limit (VA-3) never applies
    cover (cfg_valid && cfg_wlo == 0 && cfg_whi == CAPW); cover (cfg_valid && cfg_wlo == CAPW && cfg_whi == CAPW); cover (cfg_valid && cfg_wlo == CAPW + 1 && cfg_whi == CAPW + 1);
    cover (cfg_valid && cfg_wlo == 0 && cfg_whi == CAPW + 1); cover (cfg_valid && cfg_wlo > cfg_whi); cover (cfg_valid && cfg_wlo == 0 && cfg_whi == 0);
    cover (o_has && !g_fl_req);
  end
endmodule
