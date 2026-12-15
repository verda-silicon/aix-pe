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
module l1_own #(parameter NP = 2, parameter R = 8, parameter GW = 4, parameter AW = 10, parameter CAPW = 1024, parameter RQ = 4, parameter WQ = 4,
                parameter XW = 33,                                                    // width of a request's first and end word address (docs/39: 33-bit arithmetic, never wrapped)
                parameter RW = (R > 1) ? $clog2(R) : 1, parameter PW = (NP > 1) ? $clog2(NP) : 1, parameter CRW = $clog2(RQ + 1), parameter CWW = $clog2(WQ + 1),
                parameter RQP = (RQ > 1) ? $clog2(RQ) : 1, parameter WQP = (WQ > 1) ? $clog2(WQ) : 1) (
  input  wire clk, input wire rst_n,
  input  wire [NP-1:0] p_open, input wire [NP-1:0] p_fldone, input wire [NP-1:0] p_manage,
  input  wire [NP*RW-1:0] rd_ent, input wire [NP*GW-1:0] rd_gen, input wire [NP*XW-1:0] rd_lo, input wire [NP*XW-1:0] rd_hi,
  output wire [NP-1:0] rd_ok, output wire [NP*4-1:0] rd_code, input wire [NP-1:0] rd_acc, input wire [NP-1:0] rd_end,
  input  wire [NP*RW-1:0] wr_ent, input wire [NP*GW-1:0] wr_gen, input wire [NP*XW-1:0] wr_lo, input wire [NP*XW-1:0] wr_hi,
  output wire [NP-1:0] wr_ok, output wire [NP*4-1:0] wr_code, input wire [NP-1:0] wr_acc, input wire [NP-1:0] wr_end,
  input  wire [NP-1:0] rc_valid, output wire [NP-1:0] rc_ready, input wire [NP*2-1:0] rc_op, input wire [NP*RW-1:0] rc_ent, input wire [NP*(AW+1)-1:0] rc_lo, input wire [NP*(AW+1)-1:0] rc_hi,
  input  wire [NP*PW-1:0] rc_wr, input wire [NP*NP-1:0] rc_rdm, input wire [NP*GW-1:0] rc_gen,
  output wire [NP-1:0] rc_err, output wire [NP*4-1:0] rc_code, output wire [NP*2-1:0] rc_state, output wire [NP*GW-1:0] rc_gout,
  // observation: state and generation of every entry; entries that are not FREE
  output wire [R*2-1:0] o_state, output wire [R*GW-1:0] o_gen, output reg [RW:0] o_used
);
  generate if (R < 1 || NP < 1 || GW < 1 || RQ < 1 || WQ < 1 || CAPW < 1 || CAPW > (1 << AW) || XW < AW + 2) begin : g_illegal PE_ILLEGAL_PARAMETERS_l1_own u(); end endgenerate
  localparam [1:0] S_FREE = 2'd0, S_WR = 2'd1, S_SEAL = 2'd2, S_RET = 2'd3;
  localparam [1:0] OP_ACQ = 2'd0, OP_SEAL = 2'd1, OP_REL = 2'd2, OP_QRY = 2'd3;
  reg [1:0] st [0:R-1]; reg [AW:0] lo [0:R-1]; reg [AW:0] hi [0:R-1]; reg [GW-1:0] gen [0:R-1]; reg [PW-1:0] mgr [0:R-1]; reg [PW-1:0] wrp [0:R-1]; reg [NP-1:0] rdm [0:R-1];
  reg [CRW-1:0] cr [0:R*NP-1]; reg [CWW-1:0] cw [0:R*NP-1];
  reg [RW-1:0] rqe [0:NP*RQ-1]; reg [RQP-1:0] rqh [0:NP-1]; reg [RQP-1:0] rqt [0:NP-1];      // the entries of a port's outstanding read requests, in order (they end in order)
  reg [RW-1:0] wqe [0:NP*WQ-1]; reg [WQP-1:0] wqh [0:NP-1]; reg [WQP-1:0] wqt [0:NP-1];
  // ---------------------------------------------------------------- the checks of the requests (start-of-cycle state)
  genvar gp, ge;
  generate
    for (gp = 0; gp < NP; gp = gp + 1) begin : g_chk
      wire [RW-1:0] re = rd_ent[gp*RW +: RW]; wire rin = ({1'b0, re} < R); wire [RW-1:0] rx = rin ? re : {RW{1'b0}};
      wire r_own = rdm[rx][gp] || (wrp[rx] == gp);
      wire r_st = (st[rx] == S_SEAL && rdm[rx][gp]) || (st[rx] == S_WR && wrp[rx] == gp);
      wire r_bnd = (rd_lo[gp*XW +: XW] < {{(XW-AW-1){1'b0}}, lo[rx]}) || (rd_hi[gp*XW +: XW] > {{(XW-AW-1){1'b0}}, hi[rx]});
      assign rd_code[gp*4 +: 4] = (!rin || st[rx] == S_FREE) ? 4'd9 : !r_own ? 4'd8 : !r_st ? 4'd9 : (rd_gen[gp*GW +: GW] != gen[rx]) ? 4'd10 : r_bnd ? 4'd11 : 4'd0;
      assign rd_ok[gp] = (rd_code[gp*4 +: 4] == 4'd0);
      wire [RW-1:0] we = wr_ent[gp*RW +: RW]; wire win = ({1'b0, we} < R); wire [RW-1:0] wx = win ? we : {RW{1'b0}};
      wire w_bnd = (wr_lo[gp*XW +: XW] < {{(XW-AW-1){1'b0}}, lo[wx]}) || (wr_hi[gp*XW +: XW] > {{(XW-AW-1){1'b0}}, hi[wx]});
      assign wr_code[gp*4 +: 4] = (!win || st[wx] == S_FREE) ? 4'd9 : (wrp[wx] != gp) ? 4'd8 : (st[wx] != S_WR) ? 4'd9 : (wr_gen[gp*GW +: GW] != gen[wx]) ? 4'd10 : w_bnd ? 4'd11 : 4'd0;
      assign wr_ok[gp] = (wr_code[gp*4 +: 4] == 4'd0);
    end
  endgenerate
  // ---------------------------------------------------------------- control: one operation per cycle (round robin over the open ports)
  reg [PW-1:0] rr; reg gv; reg [PW-1:0] gq; integer a; reg [PW:0] ax;
  always @* begin
    gv = 1'b0; gq = {PW{1'b0}};
    for (a = NP - 1; a >= 0; a = a - 1) begin
      ax = {1'b0, rr} + a[PW:0]; if (ax >= NP) ax = ax - NP;
      if (rc_valid[ax[PW-1:0]] && p_open[ax[PW-1:0]]) begin gv = 1'b1; gq = ax[PW-1:0]; end
    end
  end
  wire [1:0] c_op = rc_op[gq*2 +: 2]; wire [RW-1:0] c_e = rc_ent[gq*RW +: RW]; wire c_in = ({1'b0, c_e} < R); wire [RW-1:0] c_x = c_in ? c_e : {RW{1'b0}};
  wire [AW:0] c_lo = rc_lo[gq*(AW+1) +: AW+1]; wire [AW:0] c_hi = rc_hi[gq*(AW+1) +: AW+1]; wire [GW-1:0] c_gen = rc_gen[gq*GW +: GW];
  wire [AW:0] capw = CAPW;
  reg c_ovl, c_wout, c_wsame; integer b, c;
  always @* begin
    c_ovl = 1'b0; for (b = 0; b < R; b = b + 1) if (st[b] != S_FREE && lo[b] < c_hi && c_lo < hi[b]) c_ovl = 1'b1;
    c_wout = 1'b0; for (c = 0; c < NP; c = c + 1) if (cw[c_x*NP + c] != {CWW{1'b0}}) c_wout = 1'b1;
    c_wsame = 1'b0; for (c = 0; c < NP; c = c + 1) if (wr_acc[c] && wr_ent[c*RW +: RW] == c_e) c_wsame = 1'b1;
  end
  reg [3:0] c_code;
  always @* begin
    c_code = 4'd0;
    if (!c_in) c_code = 4'd9;
    else case (c_op)
      OP_ACQ:  c_code = !(c_lo < c_hi && c_hi <= capw) ? 4'd4 : !p_manage[gq] ? 4'd8 : c_ovl ? 4'd12 : (st[c_x] != S_FREE) ? 4'd14 : 4'd0;
      OP_SEAL: c_code = (st[c_x] == S_FREE) ? 4'd9 : (wrp[c_x] != gq) ? 4'd8 : (st[c_x] != S_WR) ? 4'd9 : (c_gen != gen[c_x]) ? 4'd10 : (c_wout || c_wsame) ? 4'd13 : 4'd0;
      OP_REL:  c_code = (st[c_x] == S_FREE) ? 4'd9 : (mgr[c_x] != gq) ? 4'd8 : (st[c_x] == S_RET) ? 4'd9 : (c_gen != gen[c_x]) ? 4'd10 : 4'd0;
      default: c_code = 4'd0;
    endcase
  end
  wire c_do = gv && (c_code == 4'd0);
  generate
    for (gp = 0; gp < NP; gp = gp + 1) begin : g_rc
      assign rc_ready[gp] = gv && (gq == gp);
      assign rc_err[gp] = rc_valid[gp] && rc_ready[gp] && (c_code != 4'd0);
      assign rc_code[gp*4 +: 4] = c_code; assign rc_state[gp*2 +: 2] = c_in ? st[c_x] : S_FREE; assign rc_gout[gp*GW +: GW] = gen[c_x];
    end
    for (ge = 0; ge < R; ge = ge + 1) begin : g_obs assign o_state[ge*2 +: 2] = st[ge]; assign o_gen[ge*GW +: GW] = gen[ge]; end
  endgenerate
  integer u; always @* begin o_used = 0; for (u = 0; u < R; u = u + 1) o_used = o_used + ((st[u] != S_FREE) ? 1'b1 : 1'b0); end
  // ---------------------------------------------------------------- state
  integer n, p; reg zero; reg ir, dr_, iw, dw_;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    rr <= {PW{1'b0}};
    for (n = 0; n < R; n = n + 1) begin st[n] <= S_FREE; lo[n] <= {(AW+1){1'b0}}; hi[n] <= {(AW+1){1'b0}}; gen[n] <= {GW{1'b0}}; mgr[n] <= {PW{1'b0}}; wrp[n] <= {PW{1'b0}}; rdm[n] <= {NP{1'b0}}; end
    for (n = 0; n < R * NP; n = n + 1) begin cr[n] <= {CRW{1'b0}}; cw[n] <= {CWW{1'b0}}; end
    for (p = 0; p < NP; p = p + 1) begin rqh[p] <= {RQP{1'b0}}; rqt[p] <= {RQP{1'b0}}; wqh[p] <= {WQP{1'b0}}; wqt[p] <= {WQP{1'b0}}; end
  end else begin
    if (gv) rr <= (gq == NP - 1) ? {PW{1'b0}} : gq + 1'b1;
    for (n = 0; n < R; n = n + 1) begin
      zero = 1'b1;
      for (p = 0; p < NP; p = p + 1) if (cr[n*NP + p] != {CRW{1'b0}} || cw[n*NP + p] != {CWW{1'b0}}) zero = 1'b0;
      if (((st[n] == S_WR || st[n] == S_SEAL) && !p_open[mgr[n]]) || (c_do && c_op == OP_REL && c_x == n)) st[n] <= S_RET;
      else if (c_do && c_op == OP_SEAL && c_x == n) st[n] <= S_SEAL;
      else if (c_do && c_op == OP_ACQ && c_x == n) begin st[n] <= S_WR; lo[n] <= c_lo; hi[n] <= c_hi; mgr[n] <= gq; wrp[n] <= rc_wr[gq*PW +: PW]; rdm[n] <= rc_rdm[gq*NP +: NP]; end
      else if (st[n] == S_RET && zero) begin st[n] <= S_FREE; gen[n] <= gen[n] + 1'b1; end
      for (p = 0; p < NP; p = p + 1) begin
        ir = rd_acc[p] && (rd_ent[p*RW +: RW] == n); dr_ = rd_end[p] && (rqe[p*RQ + rqh[p]] == n) && (cr[n*NP + p] != {CRW{1'b0}});
        iw = wr_acc[p] && (wr_ent[p*RW +: RW] == n); dw_ = wr_end[p] && (wqe[p*WQ + wqh[p]] == n) && (cw[n*NP + p] != {CWW{1'b0}});
        if (p_fldone[p]) begin cr[n*NP + p] <= {CRW{1'b0}}; cw[n*NP + p] <= {CWW{1'b0}}; end
        else begin
          cr[n*NP + p] <= cr[n*NP + p] + (ir ? 1'b1 : 1'b0) - (dr_ ? 1'b1 : 1'b0);
          cw[n*NP + p] <= cw[n*NP + p] + (iw ? 1'b1 : 1'b0) - (dw_ ? 1'b1 : 1'b0);
        end
      end
    end
    for (p = 0; p < NP; p = p + 1) begin
      if (p_fldone[p]) begin rqh[p] <= {RQP{1'b0}}; rqt[p] <= {RQP{1'b0}}; wqh[p] <= {WQP{1'b0}}; wqt[p] <= {WQP{1'b0}}; end
      else begin
        if (rd_acc[p]) begin rqe[p*RQ + rqt[p]] <= rd_ent[p*RW +: RW]; rqt[p] <= (rqt[p] == RQ - 1) ? {RQP{1'b0}} : rqt[p] + 1'b1; end
        if (rd_end[p]) rqh[p] <= (rqh[p] == RQ - 1) ? {RQP{1'b0}} : rqh[p] + 1'b1;
        if (wr_acc[p]) begin wqe[p*WQ + wqt[p]] <= wr_ent[p*RW +: RW]; wqt[p] <= (wqt[p] == WQ - 1) ? {WQP{1'b0}} : wqt[p] + 1'b1; end
        if (wr_end[p]) wqh[p] <= (wqh[p] == WQ - 1) ? {WQP{1'b0}} : wqh[p] + 1'b1;
      end
    end
  end
endmodule
