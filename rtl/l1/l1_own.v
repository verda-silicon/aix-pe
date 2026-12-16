// Region ownership of the L1 memory subsystem (PE-1.5d; docs/60: ownership contract version 1 revision 3, mechanisms M2, M3, M5, M7 of docs/61). EXPERIMENTAL.
// One per L1. It knows ranges, states, ports, generations and outstanding counts; it schedules nothing, waits for nothing and holds no request.
//
//   table      R entries. An entry is FREE, WRITING, SEALED or RETIRING, with a half-open range [lo, hi) of word addresses, a generation of GW bits,
//              a manager port (who acquired it), a writer port and a mask of reader ports. An entry is an ARENA: software decides what lies in it.
//   requests   for the read request and the write request each port presents, `rd_ok` / `wr_ok` and a code, from the state at the start of the
//              cycle: the token (entry, generation), the port, the state and the WHOLE word range [rd_lo, rd_hi) are checked. Codes (docs/60):
//              8 OWNER, 9 STATE, 10 TOKEN, 11 BOUNDS; the lowest that applies. The checks of docs/39 (the window among them) are the port guard's.
//              `rd_acc` / `wr_acc`: the request is accepted by its channel in this cycle; `rd_end` / `wr_end`: the oldest outstanding request of
//              the port ended (last word taken; acknowledgment). Per entry and port the outstanding requests are COUNTED: the counts are the lease.
//              A port has at most RQ read and WQ write requests outstanding (the environment's bound; an acceptance beyond it would not be counted).
//   control    one channel per port (rc_*), answered in the cycle of acceptance; AT MOST ONE operation is accepted per cycle in the whole L1
//              (round robin). ACQUIRE (FREE -> WRITING; refused 4 RANGE, 8 OWNER no managing right, 12 OVERLAP with any entry that is not FREE,
//              14 INUSE), SEAL (WRITING -> SEALED by the writer; 13 BUSY while a write of the region is outstanding or accepted in this cycle),
//              RELEASE (-> RETIRING by the manager, at once, never refused for outstanding work), QUERY (state and generation).
//   retirement a RETIRING entry accepts nothing and keeps its range; it becomes FREE, with its generation incremented, in the first cycle in which
//              all its counts were zero at the start. A port's counts are cleared when its flush is done (`p_fldone`: nothing of that port can
//              still commit or return), not when it starts. An entry whose manager port is not open retires (a flush or reset of the manager).
//   precedence on one entry in one cycle (clause CT-7): manager not open or RELEASE -> RETIRING; else SEAL -> SEALED; else ACQUIRE -> WRITING;
//              else RETIRING with zero counts -> FREE. A request is never refused because of a control operation of the same cycle.
//   reset      every entry FREE, every generation zero: no register here has an unspecified value after the L1's reset.
//
// PE-1.5d.1 (docs/60 section 18.2, docs/70): two interfaces can be REGISTERED. Both parameters 0: the combinational reference above, unchanged.
//   PR = 1     registered permission check (clauses RP-1 to RP-5). The verdict of the request a port presents is computed into a register together with the
//              fields it was computed for (kept as `rd_key` / `wr_key`: the request as the client presents it, of which the token and the range are
//              functions, so that the comparison in the acceptance cycle is on raw fields and not behind the end-address addition). `rd_vld` / `wr_vld`: a valid verdict for exactly the presented fields exists; `rd_ok`, `rd_code` are that verdict.
//              A verdict is invalidated at any edge at which the state of its entry changes, so a valid verdict IS the combinational check on the state at
//              the start of the cycle: no time-of-check to time-of-use window. A verdict is not a lease: it counts nowhere and needs no cancellation.
//   RC = 1     registered control operations (clauses RC-1 to RC-7). An operation accepted in one cycle is LINEARIZED in the next: checked there against the
//              state at the start of that cycle and applied, and answered from registers one cycle later (`rc_rvalid`, one cycle, no backpressure). If its
//              port is not open in its linearization cycle it is cancelled: no effect, no answer. In the linearization cycle of a SEAL, `wr_hold[p]` tells
//              the front not to accept a write of port p for the sealed entry in that cycle: the SEAL then depends on registered counts alone and still
//              never succeeds while an accepted writer can modify the region (CT-3). With RC = 0, `rc_rvalid` is the acceptance and `wr_hold` is zero.
module l1_own #(parameter NP = 2, parameter R = 8, parameter GW = 4, parameter AW = 10, parameter CAPW = 1024, parameter RQ = 4, parameter WQ = 4,
                parameter PR = 0, parameter RC = 0,                                   // PE-1.5d.1: registered permission check; registered control operations
                parameter KW = 2 * XW,                                                // PR = 1: width of the request key (what is compared with the verdict's)
                parameter XW = 33,                                                    // width of a request's first and end word address (docs/39: 33-bit arithmetic, never wrapped)
                parameter RW = (R > 1) ? $clog2(R) : 1, parameter PW = (NP > 1) ? $clog2(NP) : 1, parameter CRW = $clog2(RQ + 1), parameter CWW = $clog2(WQ + 1),
                parameter RQP = (RQ > 1) ? $clog2(RQ) : 1, parameter WQP = (WQ > 1) ? $clog2(WQ) : 1) (
  input  wire clk, input wire rst_n,
  input  wire [NP-1:0] p_open, input wire [NP-1:0] p_fldone, input wire [NP-1:0] p_manage,
  input  wire [NP*RW-1:0] rd_ent, input wire [NP*GW-1:0] rd_gen, input wire [NP*XW-1:0] rd_lo, input wire [NP*XW-1:0] rd_hi, input wire [NP*KW-1:0] rd_key,
  output wire [NP-1:0] rd_ok, output wire [NP*4-1:0] rd_code, output wire [NP-1:0] rd_vld, input wire [NP-1:0] rd_acc, input wire [NP-1:0] rd_end,
  input  wire [NP*RW-1:0] wr_ent, input wire [NP*GW-1:0] wr_gen, input wire [NP*XW-1:0] wr_lo, input wire [NP*XW-1:0] wr_hi, input wire [NP*KW-1:0] wr_key,
  output wire [NP-1:0] wr_ok, output wire [NP*4-1:0] wr_code, output wire [NP-1:0] wr_vld, output wire [NP-1:0] wr_hold, input wire [NP-1:0] wr_acc, input wire [NP-1:0] wr_end,
  input  wire [NP-1:0] rc_valid, output wire [NP-1:0] rc_ready, input wire [NP*2-1:0] rc_op, input wire [NP*RW-1:0] rc_ent, input wire [NP*(AW+1)-1:0] rc_lo, input wire [NP*(AW+1)-1:0] rc_hi,
  input  wire [NP*PW-1:0] rc_wr, input wire [NP*NP-1:0] rc_rdm, input wire [NP*GW-1:0] rc_gen,
  output wire [NP-1:0] rc_err, output wire [NP*4-1:0] rc_code, output wire [NP*2-1:0] rc_state, output wire [NP*GW-1:0] rc_gout, output wire [NP-1:0] rc_rvalid,
  // observation: state and generation of every entry; entries that are not FREE
  output wire [R*2-1:0] o_state, output wire [R*GW-1:0] o_gen, output reg [RW:0] o_used
`ifdef FORMAL_ALIGN
  , output wire [NP*8-1:0] f_wqn, output wire [NP*8-1:0] f_rqn      // formal only (stage f.2): the outstanding writes and reads the table counts per port
`endif
`ifdef FORMAL_RDJ
  , output wire [PW-1:0] fj_fp, output wire fj_grv, output wire fj_pick, output wire [7:0] fj_grpos, output wire [AW:0] fj_grlo, output wire [AW:0] fj_grhi      // formal only (stage f.3): the watched read of T7
`endif
);
  generate if (R < 1 || NP < 1 || GW < 1 || RQ < 1 || WQ < 1 || CAPW < 1 || CAPW > (1 << AW) || XW < AW + 2) begin : g_illegal PE_ILLEGAL_PARAMETERS_l1_own u(); end endgenerate
  localparam [1:0] S_FREE = 2'd0, S_WR = 2'd1, S_SEAL = 2'd2, S_RET = 2'd3;
  localparam [1:0] OP_ACQ = 2'd0, OP_SEAL = 2'd1, OP_REL = 2'd2, OP_QRY = 2'd3;
  reg [1:0] st [0:R-1]; reg [AW:0] lo [0:R-1]; reg [AW:0] hi [0:R-1]; reg [GW-1:0] gen [0:R-1]; reg [PW-1:0] mgr [0:R-1]; reg [PW-1:0] wrp [0:R-1]; reg [NP-1:0] rdm [0:R-1];
  reg [CRW-1:0] cr [0:R*NP-1]; reg [CWW-1:0] cw [0:R*NP-1];
  reg [RW-1:0] rqe [0:NP*RQ-1]; reg [RQP-1:0] rqh [0:NP-1]; reg [RQP-1:0] rqt [0:NP-1]; reg [CRW-1:0] rqn [0:NP-1];      // the entries of a port's outstanding read requests, in order (they end in order), and how many
  reg [RW-1:0] wqe [0:NP*WQ-1]; reg [WQP-1:0] wqh [0:NP-1]; reg [WQP-1:0] wqt [0:NP-1]; reg [CWW-1:0] wqn [0:NP-1];
  // an end is taken only while the port has an outstanding request of that kind: an end that the environment gives without one changes nothing
  reg [NP-1:0] r_end, w_end; integer q;
  always @* for (q = 0; q < NP; q = q + 1) begin r_end[q] = rd_end[q] && (rqn[q] != {CRW{1'b0}}); w_end[q] = wr_end[q] && (wqn[q] != {CWW{1'b0}}); end
  // ---------------------------------------------------------------- the checks of the requests (start-of-cycle state)
  // the permission of a read / a write of port pp with these fields, on the table as it is: the code, 0 = permitted
  function [3:0] chk_r; input [PW-1:0] pp; input [RW-1:0] e; input [GW-1:0] g; input [XW-1:0] l; input [XW-1:0] h; reg rin; reg [RW-1:0] rx; reg r_own, r_st, r_bnd;
    begin
      rin = ({1'b0, e} < R); rx = rin ? e : {RW{1'b0}};
      r_own = rdm[rx][pp] || (wrp[rx] == pp);
      r_st = (st[rx] == S_SEAL && rdm[rx][pp]) || (st[rx] == S_WR && wrp[rx] == pp);
      r_bnd = (l < {{(XW-AW-1){1'b0}}, lo[rx]}) || (h > {{(XW-AW-1){1'b0}}, hi[rx]});
      chk_r = (!rin || st[rx] == S_FREE) ? 4'd9 : !r_own ? 4'd8 : !r_st ? 4'd9 : (g != gen[rx]) ? 4'd10 : r_bnd ? 4'd11 : 4'd0;
    end
  endfunction
  function [3:0] chk_w; input [PW-1:0] pp; input [RW-1:0] e; input [GW-1:0] g; input [XW-1:0] l; input [XW-1:0] h; reg win; reg [RW-1:0] wx; reg w_bnd;
    begin
      win = ({1'b0, e} < R); wx = win ? e : {RW{1'b0}};
      w_bnd = (l < {{(XW-AW-1){1'b0}}, lo[wx]}) || (h > {{(XW-AW-1){1'b0}}, hi[wx]});
      chk_w = (!win || st[wx] == S_FREE) ? 4'd9 : (wrp[wx] != pp) ? 4'd8 : (st[wx] != S_WR) ? 4'd9 : (g != gen[wx]) ? 4'd10 : w_bnd ? 4'd11 : 4'd0;
    end
  endfunction
  reg [R-1:0] chg;                                     // the state of this entry changes at the coming edge (any transition): a verdict that names it is stale after it
  reg [NP-1:0] pr_v, pw_v; reg [3:0] pr_c [0:NP-1]; reg [3:0] pw_c [0:NP-1]; reg [RW-1:0] pr_e [0:NP-1]; reg [RW-1:0] pw_e [0:NP-1]; reg [GW-1:0] pr_g [0:NP-1]; reg [GW-1:0] pw_g [0:NP-1];
  reg [KW-1:0] pr_k [0:NP-1]; reg [KW-1:0] pw_k [0:NP-1];
  wire [NP*4-1:0] rd_cc, wr_cc; wire [NP-1:0] r_same, w_same;      // the combinational check of what is presented; the presented fields are the verdict's
  genvar gp, ge;
  generate
    for (gp = 0; gp < NP; gp = gp + 1) begin : g_chk
      assign rd_cc[gp*4 +: 4] = chk_r(gp[PW-1:0], rd_ent[gp*RW +: RW], rd_gen[gp*GW +: GW], rd_lo[gp*XW +: XW], rd_hi[gp*XW +: XW]);
      assign wr_cc[gp*4 +: 4] = chk_w(gp[PW-1:0], wr_ent[gp*RW +: RW], wr_gen[gp*GW +: GW], wr_lo[gp*XW +: XW], wr_hi[gp*XW +: XW]);
      assign r_same[gp] = (pr_e[gp] == rd_ent[gp*RW +: RW]) && (pr_g[gp] == rd_gen[gp*GW +: GW]) && (pr_k[gp] == rd_key[gp*KW +: KW]);
      assign w_same[gp] = (pw_e[gp] == wr_ent[gp*RW +: RW]) && (pw_g[gp] == wr_gen[gp*GW +: GW]) && (pw_k[gp] == wr_key[gp*KW +: KW]);
      if (PR != 0) begin : g_pr
        assign rd_vld[gp] = pr_v[gp] && r_same[gp]; assign rd_code[gp*4 +: 4] = pr_c[gp]; assign rd_ok[gp] = rd_vld[gp] && (pr_c[gp] == 4'd0);
        assign wr_vld[gp] = pw_v[gp] && w_same[gp]; assign wr_code[gp*4 +: 4] = pw_c[gp]; assign wr_ok[gp] = wr_vld[gp] && (pw_c[gp] == 4'd0);
      end else begin : g_npr
        assign rd_vld[gp] = 1'b1; assign rd_code[gp*4 +: 4] = rd_cc[gp*4 +: 4]; assign rd_ok[gp] = (rd_cc[gp*4 +: 4] == 4'd0);
        assign wr_vld[gp] = 1'b1; assign wr_code[gp*4 +: 4] = wr_cc[gp*4 +: 4]; assign wr_ok[gp] = (wr_cc[gp*4 +: 4] == 4'd0);
      end
    end
  endgenerate
  // ---------------------------------------------------------------- control: one operation accepted per cycle (round robin over the open ports)
  reg [PW-1:0] rr; reg gv; reg [PW-1:0] gq; integer a; reg [PW:0] ax;
  always @* begin
    gv = 1'b0; gq = {PW{1'b0}};
    for (a = NP - 1; a >= 0; a = a - 1) begin
      ax = {1'b0, rr} + a[PW:0]; if (ax >= NP) ax = ax - NP;
      if (rc_valid[ax[PW-1:0]] && p_open[ax[PW-1:0]]) begin gv = 1'b1; gq = ax[PW-1:0]; end
    end
  end
  // the operation that is LINEARIZED in this cycle (x_*): the one accepted in this cycle (RC = 0), or the one accepted in the cycle before (RC = 1; cancelled if its port is not open now)
  reg lz_v; reg [PW-1:0] lz_p; reg [1:0] lz_op; reg [RW-1:0] lz_e; reg [AW:0] lz_lo, lz_hi; reg [PW-1:0] lz_wr; reg [NP-1:0] lz_rdm; reg [GW-1:0] lz_gen;
  wire x_v = (RC != 0) ? (lz_v && p_open[lz_p]) : gv; wire [PW-1:0] x_p = (RC != 0) ? lz_p : gq;
  wire [1:0] c_op = (RC != 0) ? lz_op : rc_op[gq*2 +: 2]; wire [RW-1:0] c_e = (RC != 0) ? lz_e : rc_ent[gq*RW +: RW]; wire c_in = ({1'b0, c_e} < R); wire [RW-1:0] c_x = c_in ? c_e : {RW{1'b0}};
  wire [AW:0] c_lo = (RC != 0) ? lz_lo : rc_lo[gq*(AW+1) +: AW+1]; wire [AW:0] c_hi = (RC != 0) ? lz_hi : rc_hi[gq*(AW+1) +: AW+1]; wire [GW-1:0] c_gen = (RC != 0) ? lz_gen : rc_gen[gq*GW +: GW];
  wire [PW-1:0] c_wr = (RC != 0) ? lz_wr : rc_wr[gq*PW +: PW]; wire [NP-1:0] c_rdm = (RC != 0) ? lz_rdm : rc_rdm[gq*NP +: NP];
  wire [AW:0] capw = CAPW;
  wire c_wrok = ({1'b0, c_wr} < NP);
  reg c_ovl, c_wout, c_wsame; integer b, c;
  always @* begin
    c_ovl = 1'b0; for (b = 0; b < R; b = b + 1) if (st[b] != S_FREE && lo[b] < c_hi && c_lo < hi[b]) c_ovl = 1'b1;
    c_wout = 1'b0; for (c = 0; c < NP; c = c + 1) if (cw[c_x*NP + c] != {CWW{1'b0}}) c_wout = 1'b1;
    c_wsame = 1'b0; for (c = 0; c < NP; c = c + 1) if (RC == 0 && wr_acc[c] && wr_ent[c*RW +: RW] == c_e) c_wsame = 1'b1;      // RC = 1: such a write is held in this cycle (wr_hold), so none is accepted
  end
  reg [3:0] c_code;
  always @* begin
    c_code = 4'd0;
    if (!c_in) c_code = 4'd9;
    else case (c_op)
      OP_ACQ:  c_code = !(c_lo < c_hi && c_hi <= capw) ? 4'd4 : (!p_manage[x_p] || !c_wrok) ? 4'd8 : c_ovl ? 4'd12 : (st[c_x] != S_FREE) ? 4'd14 : 4'd0;      // c_wrok: the writer is a port (AQ-1, revision 4)
      OP_SEAL: c_code = (st[c_x] == S_FREE) ? 4'd9 : (wrp[c_x] != x_p) ? 4'd8 : (st[c_x] != S_WR) ? 4'd9 : (c_gen != gen[c_x]) ? 4'd10 : (c_wout || c_wsame) ? 4'd13 : 4'd0;
      OP_REL:  c_code = (st[c_x] == S_FREE) ? 4'd9 : (mgr[c_x] != x_p) ? 4'd8 : (st[c_x] == S_RET) ? 4'd9 : (c_gen != gen[c_x]) ? 4'd10 : 4'd0;
      default: c_code = 4'd0;
    endcase
  end
  wire c_do = x_v && (c_code == 4'd0);
  reg [NP-1:0] rs_v; reg rs_err; reg [3:0] rs_code; reg [1:0] rs_st; reg [GW-1:0] rs_gen;      // RC = 1: the answer of the operation linearized in the cycle before
  generate
    for (gp = 0; gp < NP; gp = gp + 1) begin : g_rc
      assign rc_ready[gp] = gv && (gq == gp);
      assign wr_hold[gp] = (RC != 0) && x_v && (c_op == OP_SEAL) && (wr_ent[gp*RW +: RW] == c_e);
      if (RC != 0) begin : g_rcr
        assign rc_rvalid[gp] = rs_v[gp]; assign rc_err[gp] = rs_v[gp] && rs_err; assign rc_code[gp*4 +: 4] = rs_code; assign rc_state[gp*2 +: 2] = rs_st; assign rc_gout[gp*GW +: GW] = rs_gen;
      end else begin : g_rcc
        assign rc_rvalid[gp] = rc_valid[gp] && rc_ready[gp];
        assign rc_err[gp] = rc_valid[gp] && rc_ready[gp] && (c_code != 4'd0);
        assign rc_code[gp*4 +: 4] = c_code; assign rc_state[gp*2 +: 2] = c_in ? st[c_x] : S_FREE; assign rc_gout[gp*GW +: GW] = gen[c_x];
      end
    end
    for (ge = 0; ge < R; ge = ge + 1) begin : g_obs assign o_state[ge*2 +: 2] = st[ge]; assign o_gen[ge*GW +: GW] = gen[ge]; end
  endgenerate
  // which entries change state at the coming edge (the conditions of the state process below)
  integer cn, cp; reg czero;
  always @* for (cn = 0; cn < R; cn = cn + 1) begin
    czero = 1'b1; for (cp = 0; cp < NP; cp = cp + 1) if (cr[cn*NP + cp] != {CRW{1'b0}} || cw[cn*NP + cp] != {CWW{1'b0}}) czero = 1'b0;
    chg[cn] = ((st[cn] == S_WR || st[cn] == S_SEAL) && !p_open[mgr[cn]]) || (c_do && c_op != OP_QRY && c_x == cn) || (st[cn] == S_RET && czero);
  end
  integer u; always @* begin o_used = 0; for (u = 0; u < R; u = u + 1) o_used = o_used + ((st[u] != S_FREE) ? 1'b1 : 1'b0); end
  // ---------------------------------------------------------------- state
  integer n, p; reg zero; reg ir, dr_, iw, dw_;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    rr <= {PW{1'b0}}; lz_v <= 1'b0; rs_v <= {NP{1'b0}}; pr_v <= {NP{1'b0}}; pw_v <= {NP{1'b0}};
    for (n = 0; n < R; n = n + 1) begin st[n] <= S_FREE; lo[n] <= {(AW+1){1'b0}}; hi[n] <= {(AW+1){1'b0}}; gen[n] <= {GW{1'b0}}; mgr[n] <= {PW{1'b0}}; wrp[n] <= {PW{1'b0}}; rdm[n] <= {NP{1'b0}}; end
    for (n = 0; n < R * NP; n = n + 1) begin cr[n] <= {CRW{1'b0}}; cw[n] <= {CWW{1'b0}}; end
    for (p = 0; p < NP; p = p + 1) begin rqh[p] <= {RQP{1'b0}}; rqt[p] <= {RQP{1'b0}}; wqh[p] <= {WQP{1'b0}}; wqt[p] <= {WQP{1'b0}}; rqn[p] <= {CRW{1'b0}}; wqn[p] <= {CWW{1'b0}}; end
  end else begin
    if (gv) rr <= (gq == NP - 1) ? {PW{1'b0}} : gq + 1'b1;
    // RC = 1: the accepted operation waits one cycle; the answer of the linearized one
    lz_v <= (RC != 0) && gv;
    if (RC != 0 && gv) begin lz_p <= gq; lz_op <= rc_op[gq*2 +: 2]; lz_e <= rc_ent[gq*RW +: RW]; lz_lo <= rc_lo[gq*(AW+1) +: AW+1]; lz_hi <= rc_hi[gq*(AW+1) +: AW+1]; lz_wr <= rc_wr[gq*PW +: PW]; lz_rdm <= rc_rdm[gq*NP +: NP]; lz_gen <= rc_gen[gq*GW +: GW]; end
    rs_v <= {NP{1'b0}};
    if (RC != 0 && x_v) begin rs_v[x_p] <= 1'b1; rs_err <= (c_code != 4'd0); rs_code <= c_code; rs_st <= c_in ? st[c_x] : S_FREE; rs_gen <= gen[c_x]; end
    // PR = 1: the verdicts. Kept while the presented fields are the verdict's; stale when its entry changes at this edge; else computed anew for what is presented
    for (p = 0; p < NP; p = p + 1) if (PR != 0) begin
      if (pr_v[p] && r_same[p]) begin if ({1'b0, pr_e[p]} < R && chg[pr_e[p]]) pr_v[p] <= 1'b0; end
      else begin pr_e[p] <= rd_ent[p*RW +: RW]; pr_g[p] <= rd_gen[p*GW +: GW]; pr_k[p] <= rd_key[p*KW +: KW]; pr_c[p] <= rd_cc[p*4 +: 4];
        pr_v[p] <= !({1'b0, rd_ent[p*RW +: RW]} < R && chg[rd_ent[p*RW +: RW]]); end
      if (pw_v[p] && w_same[p]) begin if ({1'b0, pw_e[p]} < R && chg[pw_e[p]]) pw_v[p] <= 1'b0; end
      else begin pw_e[p] <= wr_ent[p*RW +: RW]; pw_g[p] <= wr_gen[p*GW +: GW]; pw_k[p] <= wr_key[p*KW +: KW]; pw_c[p] <= wr_cc[p*4 +: 4];
        pw_v[p] <= !({1'b0, wr_ent[p*RW +: RW]} < R && chg[wr_ent[p*RW +: RW]]); end
    end
    for (n = 0; n < R; n = n + 1) begin
      zero = 1'b1;
      for (p = 0; p < NP; p = p + 1) if (cr[n*NP + p] != {CRW{1'b0}} || cw[n*NP + p] != {CWW{1'b0}}) zero = 1'b0;
      if (((st[n] == S_WR || st[n] == S_SEAL) && !p_open[mgr[n]]) || (c_do && c_op == OP_REL && c_x == n)) st[n] <= S_RET;
      else if (c_do && c_op == OP_SEAL && c_x == n) st[n] <= S_SEAL;
      else if (c_do && c_op == OP_ACQ && c_x == n) begin st[n] <= S_WR; lo[n] <= c_lo; hi[n] <= c_hi; mgr[n] <= x_p; wrp[n] <= c_wr; rdm[n] <= c_rdm; end
      else if (st[n] == S_RET && zero) begin st[n] <= S_FREE; gen[n] <= gen[n] + 1'b1; end
      for (p = 0; p < NP; p = p + 1) begin
        ir = rd_acc[p] && (rd_ent[p*RW +: RW] == n); dr_ = r_end[p] && (rqe[p*RQ + rqh[p]] == n);
        iw = wr_acc[p] && (wr_ent[p*RW +: RW] == n); dw_ = w_end[p] && (wqe[p*WQ + wqh[p]] == n);
        if (p_fldone[p]) begin cr[n*NP + p] <= {CRW{1'b0}}; cw[n*NP + p] <= {CWW{1'b0}}; end
        else begin
          cr[n*NP + p] <= cr[n*NP + p] + (ir ? 1'b1 : 1'b0) - (dr_ ? 1'b1 : 1'b0);
          cw[n*NP + p] <= cw[n*NP + p] + (iw ? 1'b1 : 1'b0) - (dw_ ? 1'b1 : 1'b0);
        end
      end
    end
    for (p = 0; p < NP; p = p + 1) begin
      if (p_fldone[p]) begin rqh[p] <= {RQP{1'b0}}; rqt[p] <= {RQP{1'b0}}; wqh[p] <= {WQP{1'b0}}; wqt[p] <= {WQP{1'b0}}; rqn[p] <= {CRW{1'b0}}; wqn[p] <= {CWW{1'b0}}; end
      else begin
        if (rd_acc[p]) begin rqe[p*RQ + rqt[p]] <= rd_ent[p*RW +: RW]; rqt[p] <= (rqt[p] == RQ - 1) ? {RQP{1'b0}} : rqt[p] + 1'b1; end
        if (r_end[p]) rqh[p] <= (rqh[p] == RQ - 1) ? {RQP{1'b0}} : rqh[p] + 1'b1;
        if (wr_acc[p]) begin wqe[p*WQ + wqt[p]] <= wr_ent[p*RW +: RW]; wqt[p] <= (wqt[p] == WQ - 1) ? {WQP{1'b0}} : wqt[p] + 1'b1; end
        if (w_end[p]) wqh[p] <= (wqh[p] == WQ - 1) ? {WQP{1'b0}} : wqh[p] + 1'b1;
        rqn[p] <= rqn[p] + (rd_acc[p] ? 1'b1 : 1'b0) - (r_end[p] ? 1'b1 : 1'b0);
        wqn[p] <= wqn[p] + (wr_acc[p] ? 1'b1 : 1'b0) - (w_end[p] ? 1'b1 : 1'b0);
      end
    end
  end
`ifdef FORMAL_ALIGN
  genvar gfa; generate for (gfa = 0; gfa < NP; gfa = gfa + 1) begin : g_fa assign f_wqn[gfa*8 +: 8] = wqn[gfa]; assign f_rqn[gfa*8 +: 8] = rqn[gfa]; end endgenerate
`endif
`ifdef FORMAL_OWN
  // PE-1.5d (formal/pe1_5d.py, group own; docs/61 section 4). An inductive invariant of this module with every input free: any request with any token, address
  // and length on every port, any control operation, any opening, flush and end, in any cycle. ASSUMED of the environment, and that is all:
  //   E-a  a request is accepted only if this module permits it and its port is open (the wiring of rtl/l1/l1_front.v)
  //   E-b  a port never has more than RQ read or WQ write requests outstanding (the channels' own limits, docs/39; for reads the bound RQF of the front)
  //   E-c  a port's flush is done only while the port is not open (rtl/l1/l1_guard.v, G4)
  // SHOWN (clauses and invariants of docs/60):
  //   T1  OI-1   the ranges of the entries that are not FREE are non-empty, inside the capacity and pairwise disjoint
  //   T2  OI-7   the counts are exact: per entry and port, the count is the number of that port's outstanding requests that name the entry
  //   T3  OI-6   a FREE entry has no outstanding request of any port; OI-5: a SEALED entry has no outstanding write
  //   T4  OI-2, OI-3, OI-4   what is permitted: a write only to a WRITING entry by its writer; a read of a SEALED entry by a reader or of a WRITING entry by
  //              its writer; always with the entry's generation and the whole range inside the entry; nothing for FREE or RETIRING
  //   T5  CT-2, CT-3, CT-6   at most one control operation per cycle, only of an open port; an accepted ACQUIRE is disjoint from every entry that is not FREE;
  //              an accepted SEAL never coincides with an accepted write of its entry
  //   T6  CT-7, AQ-4, AQ-5, AQ-8   the transitions: FREE -> WRITING only by ACQUIRE; -> RETIRING exactly by RELEASE or a manager that is not open; WRITING ->
  //              SEALED exactly by SEAL without those; RETIRING -> FREE exactly when every count was zero, with the generation + 1; RETIRING never to
  //              WRITING or SEALED; generation and range change at no other time
  //   T7  FD4, FD14, TK-4   a WATCHED request (symbolic port fp, entry fe; a read and a write, chosen at any acceptance): while it is outstanding the entry
  //              is not FREE and keeps its generation and its range: nothing of an old generation is outstanding in a range that was acquired again
  //   T8  FD5, TK-3   a WATCHED token (taken at any time for entry fe): after f frees of the entry, 0 < f < 2^GW, no request and no SEAL or RELEASE with
  //              it is accepted. TKALIAS = 1 asserts the same for EVERY f > 0: false at f = 2^GW (generation wraparound), an EXPECTED COUNTEREXAMPLE that
  //              shows what the holder's duty TK-2 is for. TKRESET = 1 keeps the token across an L1 reset (the reset-invalidation part of TK-2 removed):
  //              the second expected counterexample
  parameter TKALIAS = 0; parameter TKRESET = 0;
  (* anyconst *) reg [PW-1:0] fp; (* anyconst *) reg [RW-1:0] fe; (* anyseq *) reg f_pickw, f_pickr, f_pickt;
  reg f_pv; reg [1:0] f_st [0:R-1]; reg [GW-1:0] f_gen [0:R-1]; reg [AW:0] f_lo [0:R-1]; reg [AW:0] f_hi [0:R-1]; reg [R-1:0] f_zero, f_rel, f_seal, f_acq;
  reg gw_v, gr_v; reg [CWW-1:0] gw_pos; reg [CRW-1:0] gr_pos; reg [GW-1:0] gw_gen, gr_gen; reg [AW:0] gw_lo, gw_hi, gr_lo, gr_hi;
  reg tk_v; reg [GW-1:0] tk_gen; reg [GW:0] tk_f; reg tk_rst;
  integer fa_, fb_, fc_; reg [CRW:0] f_nr; reg [CWW:0] f_nw; reg [RQP-1:0] f_xr; reg [WQP-1:0] f_xw; reg f_z;
  wire [WQP-1:0] gw_ix = (({1'b0, wqh[fp]} + gw_pos) >= WQ) ? (wqh[fp] + gw_pos - WQ) : (wqh[fp] + gw_pos);
  wire [RQP-1:0] gr_ix = (({1'b0, rqh[fp]} + gr_pos) >= RQ) ? (rqh[fp] + gr_pos - RQ) : (rqh[fp] + gr_pos);
  wire f_free_now = (st[fe] == S_RET) && f_zcur[fe] && !(((st[fe] == S_WR || st[fe] == S_SEAL) && !p_open[mgr[fe]]));
  reg [R-1:0] f_zcur;
  always @* for (fa_ = 0; fa_ < R; fa_ = fa_ + 1) begin
    f_z = 1'b1; for (fb_ = 0; fb_ < NP; fb_ = fb_ + 1) if (cr[fa_*NP + fb_] != {CRW{1'b0}} || cw[fa_*NP + fb_] != {CWW{1'b0}}) f_z = 1'b0;
    f_zcur[fa_] = f_z;
  end
  reg [XW-1:0] f_prl [0:NP-1]; reg [XW-1:0] f_prh [0:NP-1]; reg [XW-1:0] f_pwl [0:NP-1]; reg [XW-1:0] f_pwh [0:NP-1]; integer fk_;      // the range of each verdict (not stored by the design: it keeps the key)
  always @(posedge clk) for (fk_ = 0; fk_ < NP; fk_ = fk_ + 1) begin
    if (!(pr_v[fk_] && r_same[fk_])) begin f_prl[fk_] <= rd_lo[fk_*XW +: XW]; f_prh[fk_] <= rd_hi[fk_*XW +: XW]; end
    if (!(pw_v[fk_] && w_same[fk_])) begin f_pwl[fk_] <= wr_lo[fk_*XW +: XW]; f_pwh[fk_] <= wr_hi[fk_*XW +: XW]; end
  end
  reg f_xv, f_gv, f_reacq, f_sat; reg [NP-1:0] f_xp1, f_pwq; reg [PW-1:0] f_gq; reg [7:0] f_acc, f_ans, f_can;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin f_acc <= 8'd0; f_ans <= 8'd0; f_can <= 8'd0; f_sat <= 1'b0; f_reacq <= 1'b0; f_pwq <= {NP{1'b0}}; f_xv <= 1'b0; f_gv <= 1'b0; end else begin
    f_xv <= x_v; f_gv <= gv; f_gq <= gq; f_xp1 <= {{(NP-1){1'b0}}, 1'b1} << x_p; f_pwq <= pw_v; if (c_do && c_op == OP_ACQ) f_reacq <= 1'b1;
    f_acc <= f_acc + ((RC != 0 && gv) ? 8'd1 : 8'd0); f_ans <= f_ans + ((rs_v != {NP{1'b0}}) ? 8'd1 : 8'd0); f_can <= f_can + ((lz_v && !p_open[lz_p]) ? 8'd1 : 8'd0);
    if (f_acc == 8'hff) f_sat <= 1'b1;
  end
  always @(posedge clk or negedge rst_n) if (!rst_n) begin f_pv <= 1'b0; gw_v <= 1'b0; gr_v <= 1'b0; end else begin
    f_pv <= 1'b1;
    for (fa_ = 0; fa_ < R; fa_ = fa_ + 1) begin
      f_st[fa_] <= st[fa_]; f_gen[fa_] <= gen[fa_]; f_lo[fa_] <= lo[fa_]; f_hi[fa_] <= hi[fa_]; f_zero[fa_] <= f_zcur[fa_];
      f_rel[fa_] <= ((st[fa_] == S_WR || st[fa_] == S_SEAL) && !p_open[mgr[fa_]]) || (c_do && c_op == OP_REL && c_x == fa_);
      f_seal[fa_] <= c_do && c_op == OP_SEAL && c_x == fa_; f_acq[fa_] <= c_do && c_op == OP_ACQ && c_x == fa_;
    end
    // the watched write of port fp for entry fe: its place in the port's order; it ends at the acknowledgment that reaches it, or with the port's flush
    if (p_fldone[fp]) gw_v <= 1'b0;
    else if (gw_v) begin if (w_end[fp]) begin if (gw_pos == {CWW{1'b0}}) gw_v <= 1'b0; else gw_pos <= gw_pos - 1'b1; end end
    else if (f_pickw && wr_acc[fp] && wr_ent[fp*RW +: RW] == fe) begin gw_v <= 1'b1; gw_pos <= wqn[fp] - (w_end[fp] ? 1'b1 : 1'b0); gw_gen <= gen[fe]; gw_lo <= lo[fe]; gw_hi <= hi[fe]; end
    if (p_fldone[fp]) gr_v <= 1'b0;
    else if (gr_v) begin if (r_end[fp]) begin if (gr_pos == {CRW{1'b0}}) gr_v <= 1'b0; else gr_pos <= gr_pos - 1'b1; end end
    else if (f_pickr && rd_acc[fp] && rd_ent[fp*RW +: RW] == fe) begin gr_v <= 1'b1; gr_pos <= rqn[fp] - (r_end[fp] ? 1'b1 : 1'b0); gr_gen <= gen[fe]; gr_lo <= lo[fe]; gr_hi <= hi[fe]; end
  end
`ifdef FORMAL_RDJ
  assign fj_fp = fp; assign fj_grv = gr_v; assign fj_grpos = gr_pos; assign fj_grlo = gr_lo; assign fj_grhi = gr_hi;
  assign fj_pick = !p_fldone[fp] && !gr_v && f_pickr && rd_acc[fp] && rd_ent[fp*RW +: RW] == fe;      // the watched read is picked in this cycle
`endif
  // the watched token: not reset with the L1 when TKRESET = 1 (its holder survives the reset and keeps it)
  initial begin tk_v = 1'b0; tk_rst = 1'b0; end
  always @(posedge clk) begin
    if (!rst_n) begin if (TKRESET == 0) tk_v <= 1'b0; else tk_rst <= tk_v; end
    else if (!tk_v) begin if (f_pickt && {1'b0, fe} < R && !f_free_now) begin      // (not in the cycle in which the entry becomes FREE: the token read then would be the old generation's)
      tk_v <= 1'b1; tk_gen <= gen[fe]; tk_f <= {(GW+1){1'b0}}; tk_rst <= 1'b0; end end
    else if (f_free_now && !tk_f[GW]) tk_f <= tk_f + 1'b1;
  end
  always @* if (rst_n) begin
    for (fa_ = 0; fa_ < NP; fa_ = fa_ + 1) begin
`ifdef FORMAL_OWN_ENV_ASSERT
      // PE-1.5 stage f.3 (docs/86 section 3): in a harness that contains the real front, guards and channels, the four environment assumptions are ASSERTED
      assert (!rd_acc[fa_] || (rd_ok[fa_] && p_open[fa_])); assert (!wr_acc[fa_] || (wr_ok[fa_] && p_open[fa_]));       // E-a
      assert (!(rd_acc[fa_] && rqn[fa_] == RQ)); assert (!(wr_acc[fa_] && wqn[fa_] == WQ));                             // E-b
      assert (!(p_fldone[fa_] && p_open[fa_]));                                                                         // E-c
      assert (!(wr_acc[fa_] && wr_hold[fa_]));                                                                          // E-d
`else
      assume (!rd_acc[fa_] || (rd_ok[fa_] && p_open[fa_])); assume (!wr_acc[fa_] || (wr_ok[fa_] && p_open[fa_]));       // E-a
      assume (!(rd_acc[fa_] && rqn[fa_] == RQ)); assume (!(wr_acc[fa_] && wqn[fa_] == WQ));                             // E-b
      assume (!(p_fldone[fa_] && p_open[fa_]));                                                                         // E-c
      assume (!(wr_acc[fa_] && wr_hold[fa_]));                                                                          // E-d (RC = 1): a write that is held is not accepted (the front's wiring)
`endif
    end
    assume ({1'b0, fp} < NP && {1'b0, fe} < R);
    // ---- T1
    for (fa_ = 0; fa_ < R; fa_ = fa_ + 1) begin
      if (st[fa_] != S_FREE) begin assert (lo[fa_] < hi[fa_] && hi[fa_] <= capw); assert ({1'b0, mgr[fa_]} < NP && {1'b0, wrp[fa_]} < NP); end      // the writer is a port (AQ-1, revision 4)
      for (fb_ = 0; fb_ < R; fb_ = fb_ + 1) if (fa_ < fb_ && st[fa_] != S_FREE && st[fb_] != S_FREE) assert (hi[fa_] <= lo[fb_] || hi[fb_] <= lo[fa_]);
    end
    // ---- T2: the outstanding requests of every port, in order, and the counts
    for (fb_ = 0; fb_ < NP; fb_ = fb_ + 1) begin
      assert (rqn[fb_] <= RQ && wqn[fb_] <= WQ && rqh[fb_] < RQ && rqt[fb_] < RQ && wqh[fb_] < WQ && wqt[fb_] < WQ);
      assert ((({1'b0, rqh[fb_]} + rqn[fb_]) % RQ) == {1'b0, rqt[fb_]} && (({1'b0, wqh[fb_]} + wqn[fb_]) % WQ) == {1'b0, wqt[fb_]});
      for (fa_ = 0; fa_ < R; fa_ = fa_ + 1) begin
        f_nr = 0; f_xr = rqh[fb_]; for (fc_ = 0; fc_ < RQ; fc_ = fc_ + 1) begin if (fc_ < rqn[fb_] && rqe[fb_*RQ + f_xr] == fa_) f_nr = f_nr + 1'b1; f_xr = (f_xr == RQ - 1) ? {RQP{1'b0}} : f_xr + 1'b1; end
        f_nw = 0; f_xw = wqh[fb_]; for (fc_ = 0; fc_ < WQ; fc_ = fc_ + 1) begin if (fc_ < wqn[fb_] && wqe[fb_*WQ + f_xw] == fa_) f_nw = f_nw + 1'b1; f_xw = (f_xw == WQ - 1) ? {WQP{1'b0}} : f_xw + 1'b1; end
        assert ({1'b0, cr[fa_*NP + fb_]} == f_nr && {1'b0, cw[fa_*NP + fb_]} == f_nw);
      end
      f_xr = rqh[fb_]; for (fc_ = 0; fc_ < RQ; fc_ = fc_ + 1) begin if (fc_ < rqn[fb_]) assert ({1'b0, rqe[fb_*RQ + f_xr]} < R); f_xr = (f_xr == RQ - 1) ? {RQP{1'b0}} : f_xr + 1'b1; end
      f_xw = wqh[fb_]; for (fc_ = 0; fc_ < WQ; fc_ = fc_ + 1) begin if (fc_ < wqn[fb_]) assert ({1'b0, wqe[fb_*WQ + f_xw]} < R); f_xw = (f_xw == WQ - 1) ? {WQP{1'b0}} : f_xw + 1'b1; end
    end
    // ---- T3
    for (fa_ = 0; fa_ < R; fa_ = fa_ + 1) for (fb_ = 0; fb_ < NP; fb_ = fb_ + 1) begin
      if (st[fa_] == S_FREE) assert (cr[fa_*NP + fb_] == {CRW{1'b0}} && cw[fa_*NP + fb_] == {CWW{1'b0}});
      if (st[fa_] == S_SEAL) assert (cw[fa_*NP + fb_] == {CWW{1'b0}});
      if (cw[fa_*NP + fb_] != {CWW{1'b0}}) assert (wrp[fa_] == fb_);                                 // an outstanding write is the writer's
      if (cr[fa_*NP + fb_] != {CRW{1'b0}}) assert (rdm[fa_][fb_] || wrp[fa_] == fb_);                // an outstanding read is a reader's or the writer's
    end
    // ---- T4
    for (fb_ = 0; fb_ < NP; fb_ = fb_ + 1) begin
      if (wr_ok[fb_]) assert ({1'b0, wr_ent[fb_*RW +: RW]} < R && st[wr_ent[fb_*RW +: RW]] == S_WR && wrp[wr_ent[fb_*RW +: RW]] == fb_ && wr_gen[fb_*GW +: GW] == gen[wr_ent[fb_*RW +: RW]] &&
                              wr_lo[fb_*XW +: XW] >= lo[wr_ent[fb_*RW +: RW]] && wr_hi[fb_*XW +: XW] <= hi[wr_ent[fb_*RW +: RW]]);
      if (rd_ok[fb_]) assert ({1'b0, rd_ent[fb_*RW +: RW]} < R && rd_gen[fb_*GW +: GW] == gen[rd_ent[fb_*RW +: RW]] && rd_lo[fb_*XW +: XW] >= lo[rd_ent[fb_*RW +: RW]] && rd_hi[fb_*XW +: XW] <= hi[rd_ent[fb_*RW +: RW]] &&
                              ((st[rd_ent[fb_*RW +: RW]] == S_SEAL && rdm[rd_ent[fb_*RW +: RW]][fb_]) || (st[rd_ent[fb_*RW +: RW]] == S_WR && wrp[rd_ent[fb_*RW +: RW]] == fb_)));
    end
    // ---- R1 (PE-1.5d.1, clause RP-3; FR1 to FR4, FR11): a valid verdict IS the combinational check of its fields on the table as it is now
    for (fb_ = 0; fb_ < NP; fb_ = fb_ + 1) if (PR != 0) begin
      if (pr_v[fb_]) assert (pr_c[fb_] == chk_r(fb_[PW-1:0], pr_e[fb_], pr_g[fb_], f_prl[fb_], f_prh[fb_]));      // f_prl, f_prh: the range the verdict's key stands for (below)
      if (pw_v[fb_]) assert (pw_c[fb_] == chk_w(fb_[PW-1:0], pw_e[fb_], pw_g[fb_], f_pwl[fb_], f_pwh[fb_]));
      // E-e: the range is a FUNCTION of the key (the front computes it from the request's address and length): the same key, the same range
      assume (pr_k[fb_] != rd_key[fb_*KW +: KW] || (f_prl[fb_] == rd_lo[fb_*XW +: XW] && f_prh[fb_] == rd_hi[fb_*XW +: XW]));
      assume (pw_k[fb_] != wr_key[fb_*KW +: KW] || (f_pwl[fb_] == wr_lo[fb_*XW +: XW] && f_pwh[fb_] == wr_hi[fb_*XW +: XW]));
      if (rd_vld[fb_]) assert (rd_code[fb_*4 +: 4] == rd_cc[fb_*4 +: 4]);      // so what the port is told about the PRESENTED request is what the reference would say in this cycle
      if (wr_vld[fb_]) assert (wr_code[fb_*4 +: 4] == wr_cc[fb_*4 +: 4]);
      cover (pw_v[fb_] && pw_c[fb_] == 4'd0 && {1'b0, pw_e[fb_]} < R && chg[pw_e[fb_]] && c_do && c_op == OP_REL);                    // a check that succeeded, then a RELEASE before admission
      cover (pw_v[fb_] && pw_c[fb_] == 4'd0 && {1'b0, pw_e[fb_]} < R && chg[pw_e[fb_]] && !p_open[mgr[pw_e[fb_]]]);                   // ... a manager's flush or reset
      cover (pr_v[fb_] && {1'b0, pr_e[fb_]} < R && st[pr_e[fb_]] == S_RET && chg[pr_e[fb_]]);                                        // the generation changes under a pending verdict (which says STATE: R1 allows nothing else for a RETIRING entry)
      cover (!pw_v[fb_] && f_pwq[fb_] && wr_cc[fb_*4 +: 4] == 4'd0 && w_same[fb_] && f_reacq);                                         // the same fields permitted again after the entry was acquired again
    end
    // ---- R2 (clauses RC-2 to RC-7; FR6 to FR9): the control stage
    if (RC != 0) begin
      f_nr = 0; for (fb_ = 0; fb_ < NP; fb_ = fb_ + 1) f_nr = f_nr + rs_v[fb_];
      assert (f_nr <= 1);                                                        // at most one answer per cycle
      if (f_pv) assert (rs_v == (f_xv ? f_xp1 : {NP{1'b0}}));                     // an answer exactly for the operation linearized in the cycle before, to its port
      if (f_pv) assert (lz_v == f_gv && (!lz_v || lz_p == f_gq));                 // an operation waits exactly one cycle
      assert (f_acc == f_ans + f_can + (lz_v ? 1'b1 : 1'b0) + ((rs_v != {NP{1'b0}}) ? 1'b1 : 1'b0) || f_sat);      // RC-7: accepted = answered + cancelled + the two in flight
      cover (x_v && c_op == OP_SEAL && c_code == 4'd0 && wr_hold[fp]);            // a write of the entry arrives in the linearization cycle of its SEAL: held
      cover (lz_v && !p_open[lz_p]);                                              // an operation cancelled: its port closed before its linearization
      cover (x_v && c_op == OP_REL && c_do && w_end[fp] && cw[c_x*NP + fp] == 1);  // RELEASE linearized in the cycle of the last writer completion
      cover (x_v && c_op == OP_SEAL && c_code == 4'd13);
    end
    // ---- T5
    f_nr = 0; for (fb_ = 0; fb_ < NP; fb_ = fb_ + 1) begin f_nr = f_nr + rc_ready[fb_]; if (rc_ready[fb_]) assert (rc_valid[fb_] && p_open[fb_]); end
    assert (f_nr <= 1);
    if (c_do && c_op == OP_ACQ) begin
      assert (st[c_x] == S_FREE && p_manage[x_p] && c_lo < c_hi && c_hi <= capw && {1'b0, c_wr} < NP);
      for (fa_ = 0; fa_ < R; fa_ = fa_ + 1) if (st[fa_] != S_FREE) assert (c_hi <= lo[fa_] || hi[fa_] <= c_lo);
    end
    if (c_do && c_op == OP_SEAL) begin
      assert (st[c_x] == S_WR && wrp[c_x] == x_p && c_gen == gen[c_x]);
      for (fb_ = 0; fb_ < NP; fb_ = fb_ + 1) begin assert (cw[c_x*NP + fb_] == {CWW{1'b0}}); assert (!(wr_acc[fb_] && wr_ent[fb_*RW +: RW] == c_x)); end
    end
    if (c_do && c_op == OP_REL) assert ((st[c_x] == S_WR || st[c_x] == S_SEAL) && mgr[c_x] == x_p && c_gen == gen[c_x]);
    // ---- T6
    if (f_pv) for (fa_ = 0; fa_ < R; fa_ = fa_ + 1) begin
      case (f_st[fa_])
        S_FREE: begin assert (st[fa_] == (f_acq[fa_] ? S_WR : S_FREE)); assert (gen[fa_] == f_gen[fa_]); end
        S_WR:   begin assert (st[fa_] == (f_rel[fa_] ? S_RET : f_seal[fa_] ? S_SEAL : S_WR)); assert (gen[fa_] == f_gen[fa_] && lo[fa_] == f_lo[fa_] && hi[fa_] == f_hi[fa_]); end
        S_SEAL: begin assert (st[fa_] == (f_rel[fa_] ? S_RET : S_SEAL)); assert (gen[fa_] == f_gen[fa_] && lo[fa_] == f_lo[fa_] && hi[fa_] == f_hi[fa_]); end
        default: begin
          assert (st[fa_] == (f_zero[fa_] ? S_FREE : S_RET));                                        // never back to WRITING or SEALED
          assert (gen[fa_] == (f_zero[fa_] ? f_gen[fa_] + 1'b1 : f_gen[fa_]));
          if (!f_zero[fa_]) assert (lo[fa_] == f_lo[fa_] && hi[fa_] == f_hi[fa_]);
        end
      endcase
    end
    // ---- T7
    if (gw_v) begin
      assert ({1'b0, gw_pos} < wqn[fp] && wqe[fp*WQ + gw_ix] == fe);                                 // where the watched request stands in its port's order
      assert (st[fe] != S_FREE && gen[fe] == gw_gen && lo[fe] == gw_lo && hi[fe] == gw_hi);
    end
    if (gr_v) begin
      assert ({1'b0, gr_pos} < rqn[fp] && rqe[fp*RQ + gr_ix] == fe);
      assert (st[fe] != S_FREE && gen[fe] == gr_gen && lo[fe] == gr_lo && hi[fe] == gr_hi);
    end
    // ---- T8
    if (tk_v && !tk_rst && !tk_f[GW]) assert (gen[fe] == tk_gen + tk_f[GW-1:0]);
    if (tk_v && (TKRESET != 0 || !tk_rst) && tk_f != {(GW+1){1'b0}} && (TKALIAS != 0 || !tk_f[GW])) begin
      for (fb_ = 0; fb_ < NP; fb_ = fb_ + 1) begin
        assert (!(wr_ok[fb_] && wr_ent[fb_*RW +: RW] == fe && wr_gen[fb_*GW +: GW] == tk_gen));
        assert (!(rd_ok[fb_] && rd_ent[fb_*RW +: RW] == fe && rd_gen[fb_*GW +: GW] == tk_gen));
      end
      assert (!(c_do && (c_op == OP_SEAL || c_op == OP_REL) && c_x == fe && c_gen == tk_gen));
    end
    if (TKRESET != 0 && tk_v && tk_rst) begin                                                        // a token that survived an L1 reset is stale whatever was freed
      for (fb_ = 0; fb_ < NP; fb_ = fb_ + 1) begin
        assert (!(wr_ok[fb_] && wr_ent[fb_*RW +: RW] == fe && wr_gen[fb_*GW +: GW] == tk_gen));
        assert (!(rd_ok[fb_] && rd_ent[fb_*RW +: RW] == fe && rd_gen[fb_*GW +: GW] == tk_gen));
      end
    end
    // ---- reachability
    cover (f_pv && f_st[fe] == S_RET && st[fe] == S_FREE);                                           // a retirement completes
    cover (f_pv && f_st[fe] == S_RET && st[fe] == S_FREE && gen[fe] == {GW{1'b0}} && f_gen[fe] == {GW{1'b1}});      // the generation wraps
    cover (st[fe] == S_RET && gw_v);                                                                 // released with a write still outstanding: it stays RETIRING
    cover (st[fe] == S_RET && gr_v);
    cover (c_do && c_op == OP_REL && c_x == fe && wr_acc[fp] && wr_ent[fp*RW +: RW] == fe);          // RELEASE in the cycle of a newly accepted write (CT-3)
    if (RC == 0) cover (x_v && c_op == OP_SEAL && c_code == 4'd13 && c_wsame && !c_wout);                          // SEAL refused BUSY only because of a write accepted in this cycle
    cover (x_v && c_op == OP_SEAL && c_code == 4'd9 && st[c_x] == S_RET);                             // a seal attempted on a RETIRING entry: refused (AQ-8)
    cover (x_v && c_op == OP_ACQ && c_code == 4'd12);                                                 // overlap refused
    cover (x_v && c_op == OP_ACQ && c_code == 4'd14 && st[c_x] == S_RET);                             // the entry itself is still retiring
    cover (st[fe] == S_RET && !f_zcur[fe] && w_end[fp] && cw[fe*NP + fp] == 1 && x_v);                // the last count decrement in the cycle of a control operation (CT-7)
    cover (f_pv && f_st[fe] == S_WR && st[fe] == S_RET && !p_open[mgr[fe]] && cw[fe*NP + fp] != 0 && mgr[fe] != fp);      // manager flush with another port's write outstanding (FD12)
    cover (tk_v && tk_f != 0 && st[fe] == S_WR);                                                     // the entry lives again while an old token exists
  end
`ifdef FORMAL_OWN_CTLW
  // PE-1.5 stage e, FE1: the waiting bound of the control arbiter. A port that offers a control operation and is open is accepted after at most NP - 1 cycles
  // of waiting, whatever the other ports do (round robin; one acceptance per cycle in both control modes). Helper: the distance from the pointer to a waiting
  // port shrinks by at least one per cycle it waits.
  reg [PW:0] f_cw [0:NP-1]; integer fw_; reg [PW:0] f_ds;
  integer fv_; always @(posedge clk) for (fv_ = 0; fv_ < NP; fv_ = fv_ + 1) f_cw[fv_] <= (rst_n && rc_valid[fv_] && p_open[fv_] && !rc_ready[fv_]) ? f_cw[fv_] + 1'b1 : {(PW+1){1'b0}};
  always @(*) if (rst_n) for (fw_ = 0; fw_ < NP; fw_ = fw_ + 1) begin
    f_ds = (fw_ >= {1'b0, rr}) ? (fw_ - {1'b0, rr}) : (fw_ + NP - {1'b0, rr});
    assert (rr < NP);
    assert (f_cw[fw_] <= NP - 1);
    if (f_cw[fw_] != 0) assert ({1'b0, f_ds} + {1'b0, f_cw[fw_]} <= NP - 1);
    if (rc_valid[fw_] && p_open[fw_] && !rc_ready[fw_]) assert (f_cw[fw_] < NP - 1);      // it is not made to wait an NP-th cycle
    cover (f_cw[fw_] == NP - 1 && NP > 1);
  end
`endif
`endif
endmodule
