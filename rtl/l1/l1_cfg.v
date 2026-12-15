// Configuration validity of one L1 port (PE-1.5d, mechanism M1; docs/60 clauses CF-1 to CF-9; finding F-1 of docs/55). EXPERIMENTAL.
// In front of the window inputs of the port guard (rtl/l1/l1_guard.v, unchanged). With it a window configuration reaches a port only as an UPDATE:
//
//   update     `cfg_valid` with cfg_wlo, cfg_whi (word addresses) and cfg_manage, answered in the same cycle: `cfg_ok`, or `cfg_err` (code CONFIG).
//   valid      0 <= cfg_wlo <= cfg_whi <= CAPW. cfg_wlo = cfg_whi is the EMPTY window: valid, the port is disabled (it opens and every request
//              is refused with RANGE by the guard). Everything else is invalid: cfg_wlo > cfg_whi; cfg_whi > CAPW, an empty window beyond it included.
//   rejected   an invalid update changes NOTHING: not the pending configuration, not the active window, no transaction. Nothing is clipped.
//   pending    a valid update replaces the pending configuration, whole. The guard latches its window from it when the port opens (FL-4), so the
//              active window of an open port is always a valid one, and the guard's own limit (a window beyond the capacity latched as the
//              capacity, clause VA-3 of docs/39) can never apply.
//   opening    a port with no accepted valid configuration cannot open: the guard sees the flush request held until one exists.
//   reset      the L1's reset clears the pending configuration: after it every port needs a valid update before it opens again (RS-8).
// `a_manage`, `a_wlo`, `a_whi`: the managing right and the window that were pending when the port opened: latched at the same edge and from the same
// registers as the guard's window, so while the port is open they ARE the active window (shown with the guard: formal/pe1_5d.py, FD8). The PE's
// DMA controllers validate descriptors against them, so the three modules cannot disagree about window or capacity (finding F-1).
module l1_cfg #(parameter AW = 10, parameter CAPW = 1024) (
  input  wire clk, input wire rst_n,
  input  wire cfg_valid, input wire [AW:0] cfg_wlo, input wire [AW:0] cfg_whi, input wire cfg_manage, output wire cfg_ok, output wire cfg_err,
  input  wire fl_req, input wire g_open,
  output wire g_fl_req, output wire [AW:0] g_wlo, output wire [AW:0] g_whi, output reg a_manage, output reg [AW:0] a_wlo, output reg [AW:0] a_whi,
  output wire o_has, output wire o_pm                  // observation: a valid configuration is pending; its managing right
);
  generate if (CAPW < 1 || CAPW > (1 << AW)) begin : g_illegal PE_ILLEGAL_PARAMETERS_l1_cfg u(); end endgenerate
  wire [AW:0] capw = CAPW;
  wire ok = (cfg_wlo <= cfg_whi) && (cfg_whi <= capw);
  reg pv, pm; reg [AW:0] plo, phi;
  assign cfg_ok = cfg_valid && ok; assign cfg_err = cfg_valid && !ok;
  assign g_fl_req = fl_req || !pv; assign g_wlo = plo; assign g_whi = phi; assign o_has = pv; assign o_pm = pm;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin pv <= 1'b0; pm <= 1'b0; plo <= {(AW+1){1'b0}}; phi <= {(AW+1){1'b0}}; a_manage <= 1'b0; a_wlo <= {(AW+1){1'b0}}; a_whi <= {(AW+1){1'b0}}; end
  else begin
    if (cfg_valid && ok) begin pv <= 1'b1; pm <= cfg_manage; plo <= cfg_wlo; phi <= cfg_whi; end
    if (!g_open) begin a_manage <= pm; a_wlo <= plo; a_whi <= phi; end      // the values of the last cycle the port was not open: the edge at which the guard latched its window
  end
`ifdef FORMAL_CFG
  // PE-1.5d (formal/pe1_5d.py, group cfg). Inductive, every input free.
  //   K1  the pending configuration, once there is one, is valid: plo <= phi <= CAPW                                   (the source of invariant OI-8)
  //   K2  an invalid update changes nothing: the registers after it are the registers before it                        (CF-3; FD21 at this module)
  //   K3  without a pending configuration the guard is held closed: g_fl_req                                            (CF-5)
  //   K4  the active copy is a valid window at all times                                                              (OI-8)
  reg f_pv; reg f_v, f_ok, f_pvq, f_pm; reg [AW:0] f_lo, f_hi;
  always @(posedge clk or negedge rst_n) if (!rst_n) f_pv <= 1'b0; else begin f_pv <= 1'b1; f_v <= cfg_valid; f_ok <= ok; f_pvq <= pv; f_pm <= pm; f_lo <= plo; f_hi <= phi; end
  always @* if (rst_n) begin
    assert (plo <= phi && phi <= capw);                                                                      // K1 (before the first valid update: the reset values, the empty window at zero)
    if (!pv) assert (plo == {(AW+1){1'b0}} && phi == {(AW+1){1'b0}});
    if (f_pv && !(f_v && f_ok)) assert (pv == f_pvq && pm == f_pm && plo == f_lo && phi == f_hi);            // K2
    assert (pv || g_fl_req);                                                                                 // K3
    assert (a_wlo <= a_whi && a_whi <= capw);                                                                // K4: the active copy is valid (zero before the first opening)
    assert (!(cfg_ok && cfg_err));
    cover (cfg_err && cfg_whi > capw); cover (cfg_err && cfg_wlo > cfg_whi); cover (cfg_ok && cfg_wlo == cfg_whi); cover (cfg_ok && cfg_wlo == capw && cfg_whi == capw);
    cover (cfg_ok && cfg_wlo == {(AW+1){1'b0}} && cfg_whi == capw); cover (pv && cfg_err);
    cover (cfg_err && cfg_wlo == cfg_whi && cfg_whi > capw); cover (cfg_ok && cfg_whi == {(AW+1){1'b0}});      // the empty window beyond the capacity: invalid; at zero: valid
  end
`endif
endmodule
